"""Resolve the 8 unknown single-byte codes of Haruka1 by atlas OCR.

Pipeline:
  * decode the 39 single-texture GT1G pages (DXT5 + global-Morton w/ transpose)
  * verify atlas ordering (code-ordered vs glyph-ordered) using KNOWN mappings
  * OCR the 8 unknown-code cells (91,93,97..102) via template match vs system fonts
  * emit clean labeled PNGs for human verification
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_02998e94bd'))
from cdar import CDAR
import numpy as np
from PIL import Image, ImageFont, ImageDraw
cd = CDAR(_ptp_config.value('input_bb343c1eef'))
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
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
UNK = [91, 93, 97, 98, 99, 100, 101, 102]

def u16(entry):
    raw = cd.data(entry)
    n = len(raw) // 2
    return list(struct.unpack('<%dH' % n, raw[:n * 2]))
c2768 = u16(2768)

def gchar(g):
    cp = c2768[g]
    try:
        return bytes([cp] if cp < 128 else cp.to_bytes(2, 'big')).decode('cp932')
    except Exception:
        return None

def decode_block(blk):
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
    out = np.zeros((4, 4, 4), np.uint8)
    for i in range(16):
        lx = i & 3
        ly = i >> 2
        ai = ab >> 3 * i & 7
        ci = cb >> 2 * i & 3
        out[ly, lx] = list(cols[ci]) + [al[ai]]
    return out

def mdec(j):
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

def decode_page(eid, transpose=True):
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
    nb = w // 4 * (h // 4)
    data = d[p:p + nb * 16]
    bw, bh = (w // 4, h // 4)
    full = np.zeros((h, w, 4), np.uint8)
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        col, row = mdec(by * bw + bx)
        src = col * bw + row if transpose else row * bw + col
        blk = data[src * 16:src * 16 + 16]
        full[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4] = decode_block(blk)
    return full
_pages = {}

def page(k):
    if k not in _pages:
        _pages[k] = decode_page(SINGLES[k])
    return _pages[k]

def cell_lum(global_idx):
    k = global_idx // 256
    c = global_idx % 256
    A = page(k)
    cy = c // 16
    cx = c % 16
    return A[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0].astype(np.int16)

def binarize(mat, thr=110):
    return (mat > thr).astype(np.float32)

def center_norm(bin_img, size=16):
    ys, xs = np.where(bin_img > 0)
    if len(ys) == 0:
        return np.zeros((size, size), np.float32)
    y0, y1, x0, x1 = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
    crop = bin_img[y0:y1, x0:x1]
    ch, cw = crop.shape
    s = max(ch, cw)
    pad = np.zeros((s, s), np.float32)
    oy, ox = ((s - ch) // 2, (s - cw) // 2)
    pad[oy:oy + ch, ox:ox + cw] = crop
    im = Image.fromarray((pad * 255).astype(np.uint8)).resize((size, size), Image.BILINEAR)
    return (np.array(im) > 128).astype(np.float32)

def cosine(a, b):
    a = a.ravel()
    b = b.ravel()
    n = np.linalg.norm(a) * np.linalg.norm(b)
    return float((a * b).sum() / n) if n > 0 else 0.0
FONTS = {}
for nm in ['BIZ-UDGothicR.ttc', 'YuGothR.ttc', 'msgothic.ttc', 'UDDigiKyokashoN-R.ttc', 'YuGothM.ttc', 'meiryo.ttc']:
    try:
        FONTS[nm] = ImageFont.truetype('/c/Windows/Fonts/' + nm, 32)
    except Exception:
        pass
print('loaded fonts:', list(FONTS))

def is_ideograph(cp):
    return 13312 <= cp <= 19903 or 19968 <= cp <= 40959 or 63744 <= cp <= 64255 or (44032 <= cp <= 55215)
cands = set()
for cp in c2768:
    if not cp or is_ideograph(cp):
        continue
    try:
        ch = bytes([cp] if cp < 128 else cp.to_bytes(2, 'big')).decode('cp932')
        cands.add(ch)
    except Exception:
        pass
for ch in mp.values():
    cands.add(ch)
cands = sorted(cands)
print('candidate chars:', len(cands))
_ref = {}

def ref_norm(ch, fn):
    key = (ch, fn)
    if key in _ref:
        return _ref[key]
    f = FONTS[fn]
    im = Image.new('L', (48, 48), 0)
    dr = ImageDraw.Draw(im)
    dr.text((6, 4), ch, fill=255, font=f)
    b = (np.array(im) > 128).astype(np.float32)
    n = center_norm(b, 16)
    _ref[key] = n
    return n

def ocr_cell(global_idx, fontname):
    cell = center_norm(binarize(cell_lum(global_idx)), 16)
    if cell.sum() == 0:
        return [('(empty)', 0.0)]
    scored = []
    for ch in cands:
        r = ref_norm(ch, fontname)
        if r.sum() == 0:
            continue
        scored.append((ch, cosine(cell, r)))
    scored.sort(key=lambda x: -x[1])
    return scored[:5]
cp2g = {}
for g, cp in enumerate(c2768):
    if cp and cp not in cp2g:
        cp2g[cp] = g
code2g = {}
for c, ch in mp.items():
    try:
        cp = int.from_bytes(ch.encode('cp932'), 'big')
    except Exception:
        continue
    g = cp2g.get(cp)
    if g is not None:
        code2g[c] = g
print('known code->glyph derived:', len(code2g), '/', len(mp))
print('\n=== ORDERING CHECK (known codes) ===')
test_codes = [14, 15, 20, 1, 127, 30, 40, 50, 60, 94]
best_code_ord, best_glyph_ord = (0, 0)
rows = []
for c in test_codes:
    if c not in mp:
        continue
    ch = mp[c]
    g = code2g.get(c)
    if g is None:
        continue
    s_code = ocr_cell(c, 'msgothic.ttc')
    s_glyph = ocr_cell(g, 'msgothic.ttc')
    rank_code = [x[0] for x in s_code].index(ch) + 1 if ch in [x[0] for x in s_code] else 99
    rank_glyph = [x[0] for x in s_glyph].index(ch) + 1 if ch in [x[0] for x in s_glyph] else 99
    if rank_code <= rank_glyph:
        best_code_ord += 1
    else:
        best_glyph_ord += 1
    rows.append((c, ch, g, rank_code, rank_glyph, s_code[0], s_glyph[0]))
print('code-ordering wins on %d/%d tested; glyph-ordering %d' % (best_code_ord, len(rows), best_glyph_ord))
for c, ch, g, rc, rg, sc, sg in rows:
    print('  code 0x%02x %s glyph %d | code-cell rank=%s top=%s %.2f | glyph-cell rank=%s top=%s %.2f' % (c, ch, g, rc, sc[0], sc[1], rg, sg[0], sg[1]))
print('\n=== OCR of 8 UNKNOWN CODES ===')
for c in UNK:
    print('\n-- code 0x%02x --' % c)
    for fn in ['msgothic.ttc', 'YuGothR.ttc', 'BIZ-UDGothicR.ttc']:
        if fn not in FONTS:
            continue
        top = ocr_cell(c, fn)
        print('  %-18s' % fn, '  '.join(('%s %.2f' % (t, s) for t, s in top)))

def save_cell_png(global_idx, path, scale=80, label=None):
    A = page(global_idx // 256)
    cy = global_idx % 256 // 16
    cx = global_idx % 256 % 16
    lum = A[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0]
    bw_img = Image.fromarray((lum > 110).astype(np.uint8) * 255).resize((scale, scale), Image.NEAREST)
    if label:
        cap = Image.new('L', (scale, scale + 18), 255)
        cap.paste(bw_img, (0, 0))
        d = ImageDraw.Draw(cap)
        d.text((4, scale + 2), label, fill=0, font=ImageFont.load_default())
        cap.save(path)
    else:
        bw_img.save(path)
sc, gap = (80, 10)
strip = Image.new('L', (len(UNK) * (sc + gap) + gap, sc + 24), 255)
d = ImageDraw.Draw(strip)
for i, c in enumerate(UNK):
    A = page(0)
    cy = c % 256 // 16
    cx = c % 256 % 16
    lum = A[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0]
    cim = Image.fromarray((lum > 110).astype(np.uint8) * 255).resize((sc, sc), Image.NEAREST)
    x = gap + i * (sc + gap)
    y = 2
    strip.paste(cim, (x, y))
    d.text((x + sc // 2 - 12, y + sc + 2), '0x%02x' % c, fill=0, font=ImageFont.load_default())
strip.save(_ptp_config.value('input_f204f50cf7'))
print('\nwrote candidate8.png')
scale, gap = (40, 2)
W = 16 * (scale + gap) + gap
H = 16 * (scale + gap) + gap
pg = Image.new('L', (W, H), 255)
small = ImageFont.load_default()
for cell in range(256):
    cy, cx = (cell // 16, cell % 16)
    A = page(0)
    lum = A[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0]
    cim = Image.fromarray((lum > 110).astype(np.uint8) * 255).resize((scale, scale), Image.NEAREST)
    x = gap + cx * (scale + gap)
    y = gap + cy * (scale + gap)
    pg.paste(cim, (x, y))
    d2 = ImageDraw.Draw(pg)
    d2.text((x + 1, y + 1), '%d' % cell, fill=128, font=small)
    if cell in mp:
        d2.text((x + 1, y + scale - 12), mp[cell], fill=0, font=small)
pg.save(_ptp_config.value('input_8d0d39d633'))
print('wrote page0_codes.png')
