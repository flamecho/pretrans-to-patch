"""OCR the Haruka1 GXT/GT1G font atlas to resolve single-byte glyph codes.

Atlas = 39 single-texture GT1G pages, each 256x256, DXT5.
CORRECT decode: DXT5 decode + Morton (block-level) DE-SWIZZLE, then use the
luminance (R) channel as the glyph (font is grayscale; alpha is unreliable).
Cells are ordered by glyph_index within each page.
charlist2768[g] = SJIS of glyph g (the font's glyph table).
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_f8deaf3310'))
from cdar import CDAR
import numpy as np
from PIL import Image, ImageFont, ImageDraw
cd = CDAR(_ptp_config.value('input_cca45ea148'))
SINGLES = []
for i in range(cd.count):
    try:
        raw = cd.raw(i)
        d2 = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if d2[:4] == b'GT1G':
        _, _, tc, _, _ = struct.unpack_from('<IIIII', d2, 8)
        if tc == 1:
            SINGLES.append(i)
assert len(SINGLES) == 39, len(SINGLES)

def decode_dxt5(data, w, h):
    img = np.zeros((h, w, 4), np.uint8)
    pos = 0
    for by in range(h // 4):
        for bx in range(w // 4):
            blk = data[pos:pos + 16]
            pos += 16
            a0, a1 = (blk[0], blk[1])
            ab = int.from_bytes(blk[2:8], 'little')
            if a0 > a1:
                al = [a0, a1, (6 * a0 + a1) // 7, (5 * a0 + 2 * a1) // 7, (4 * a0 + 3 * a1) // 7, (3 * a0 + 4 * a1) // 7, (2 * a0 + 5 * a1) // 7, (a0 + 6 * a1) // 7]
            else:
                al = [a0, a1, (4 * a0 + a1) // 5, (3 * a0 + 2 * a1) // 5, (2 * a0 + 3 * a1) // 5, (a0 + 4 * a1) // 5, 0, 255]
            c0 = struct.unpack_from('<H', blk, 8)[0]
            c1 = struct.unpack_from('<H', blk, 10)[0]

            def rgb(v):
                return ((v >> 11 & 31) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
            r0, g0, b0 = rgb(c0)
            r1, g1, b1 = rgb(c1)
            if c0 > c1:
                cols = [(r0, g0, b0), (r1, g1, b1), ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3), ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3)]
            else:
                cols = [(r0, g0, b0), (r1, g1, b1), ((r0 + r1) // 2, (g0 + g1) // 2, (b0 + b1) // 2), (0, 0, 0)]
            cb = struct.unpack_from('<I', blk, 12)[0]
            for i in range(16):
                lx = i & 3
                ly = i >> 2
                ai = ab >> 3 * i & 7
                ci = cb >> 2 * i & 3
                img[by * 4 + ly, bx * 4 + lx] = cols[ci] + (al[ai],)
    return img

def morton_decode(j):
    col = row = 0
    i = 0
    while j > 0:
        if i % 2 == 0:
            col |= (j & 1) << i // 2
        else:
            row |= (j & 1) << i // 2
        j >>= 1
        i += 1
    return (col, row)

def deswizzle(img):
    h, w = img.shape[:2]
    bw, bh = (w // 4, h // 4)
    out = np.zeros_like(img)
    for r in range(bw * bh):
        col, row = morton_decode(r)
        if col < bw and row < bh:
            out[r // bw * 4:(r // bw + 1) * 4, r % bw * 4:(r % bw + 1) * 4] = img[row * 4:row * 4 + 4, col * 4:col * 4 + 4]
    return out

def decode_page(eid):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    _, dataOff, tc, _, _ = struct.unpack_from('<IIIII', d, 8)
    offs = struct.unpack_from('<I', d, dataOff)[0]
    eo = dataOff + offs
    mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = d[eo:eo + 8]
    w = 1 << (dim & 15)
    h = 1 << ((dim & 240) >> 4)
    p = eo + 8
    if extHdr > 0:
        p += struct.unpack_from('<I', d, p)[0]
    nblocks = w // 4 * (h // 4)
    data = d[p:p + nblocks * 16]
    img = decode_dxt5(data, w, h)
    img = deswizzle(img)
    return img[:, :, 0].astype(np.int16)
_page_cache = {}

def page_alpha(k):
    if k not in _page_cache:
        _page_cache[k] = decode_page(SINGLES[k])
    return _page_cache[k]

def cell_lum(global_idx):
    k = global_idx // 256
    cell = global_idx % 256
    A = page_alpha(k)
    cy = cell // 16
    cx = cell % 16
    return A[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16]

def binarize(mat, thr=110):
    return (mat > thr).astype(np.uint8)

def center_norm(bin_img, size=16):
    """crop to bbox, center into size x size preserving aspect (no stretch)."""
    ys, xs = np.where(bin_img > 0)
    if len(ys) == 0:
        return np.zeros((size, size), np.uint8)
    y0, y1, x0, x1 = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
    crop = bin_img[y0:y1, x0:x1].astype(np.float32)
    ch, cw = crop.shape
    s = max(ch, cw)
    pad = np.zeros((s, s), np.float32)
    oy = (s - ch) // 2
    ox = (s - cw) // 2
    pad[oy:oy + ch, ox:ox + cw] = crop
    im = Image.fromarray((pad * 255).astype(np.uint8)).resize((size, size), Image.BILINEAR)
    return (np.array(im) > 128).astype(np.uint8)

def iou(a, b):
    inter = (a & b).sum()
    union = (a | b).sum()
    return float(inter) / union if union else 0.0
FONTS = {}
for nm in ['BIZ-UDGothicR.ttc', 'YuGothR.ttc', 'msgothic.ttc', 'UDDigiKyokashoN-R.ttc', 'YuGothM.ttc', 'meiryo.ttc']:
    try:
        FONTS[nm] = ImageFont.truetype('/c/Windows/Fonts/' + nm, 28)
    except Exception:
        pass
_ref_cache = {}

def ref_norm(ch, fontname, size=16):
    key = (ch, fontname, size)
    if key in _ref_cache:
        return _ref_cache[key]
    f = FONTS[fontname]
    im = Image.new('L', (44, 44), 0)
    dr = ImageDraw.Draw(im)
    dr.text((4, 2), ch, fill=255, font=f)
    b = (np.array(im) > 128).astype(np.uint8)
    n = center_norm(b, size)
    _ref_cache[key] = n
    return n

def ocr_cell(global_idx, candidates, fontname, size=16):
    cell = center_norm(binarize(cell_lum(global_idx)), size)
    best = (None, -1.0)
    for ch in candidates:
        s = iou(cell, ref_norm(ch, fontname, size))
        if s > best[1]:
            best = (ch, s)
    return best
c2768 = list(struct.unpack('<%dH' % (len(cd.data(2768)) // 2), cd.data(2768)[:len(cd.data(2768)) // 2 * 2]))

def gchar(g):
    cp = c2768[g]
    try:
        return bytes([cp] if cp < 128 else cp.to_bytes(2, 'big')).decode('cp932')
    except:
        return '?'
if __name__ == '__main__':
    kana = 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん'
    punct = '、。「」『』（）！？…ー〜・'
    latin = ''.join((chr(c) for c in range(33, 127)))
    cands = kana + punct + latin
    for fn in ['BIZ-UDGothicR.ttc', 'YuGothR.ttc', 'msgothic.ttc', 'UDDigiKyokashoN-R.ttc']:
        if fn not in FONTS:
            continue
        bch, bs = ocr_cell(0, cands, fn)
        print('font %-22s glyph0 OCR->%r iou=%.3f  charlist2768[0]=%r' % (fn, bch, bs, gchar(0)))
