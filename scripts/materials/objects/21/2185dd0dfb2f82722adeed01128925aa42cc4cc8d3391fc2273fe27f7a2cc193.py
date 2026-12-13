"""Auto-score swizzle candidates by matching cells to expected glyphs (both orderings)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_329da03445'))
from cdar import CDAR
import numpy as np
from PIL import Image, ImageFont, ImageDraw
cd = CDAR(_ptp_config.value('input_a41ecf498f'))
SINGLES = []
for i in range(cd.count):
    try:
        raw = cd.raw(i)
        d2 = zlib.decompress(raw) if raw[0] == 120 else raw
    except:
        continue
    if d2[:4] == b'GT1G':
        _, _, tc, _, _ = struct.unpack_from('<IIIII', d2, 8)
        if tc == 1:
            SINGLES.append(i)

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
raw = cd.raw(SINGLES[0])
d = zlib.decompress(raw) if raw[0] == 120 else raw
_, dataOff, _, _, _ = struct.unpack_from('<IIIII', d, 8)
offs = struct.unpack_from('<I', d, dataOff)[0]
eo = dataOff + offs
_, fmt, dim, _, _, _, _, extHdr = d[eo:eo + 8]
w = 1 << (dim & 15)
h = 1 << ((dim & 240) >> 4)
p = eo + 8
if extHdr > 0:
    p += struct.unpack_from('<I', d, p)[0]
nb = w // 4 * (h // 4)
data = d[p:p + nb * 16]
bw, bh = (w // 4, h // 4)

def u16(entry):
    r = cd.data(entry)
    n = len(r) // 2
    return list(struct.unpack('<%dH' % n, r[:n * 2]))
c2768 = u16(2768)

def gchar(g):
    cp = c2768[g]
    try:
        return bytes([cp] if cp < 128 else cp.to_bytes(2, 'big')).decode('cp932')
    except:
        return None
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
FONTS = {}
for nm in ['msgothic.ttc', 'YuGothR.ttc', 'BIZ-UDGothicR.ttc']:
    try:
        FONTS[nm] = ImageFont.truetype('/c/Windows/Fonts/' + nm, 28)
    except:
        pass

def is_ideo(cp):
    return 13312 <= cp <= 19903 or 19968 <= cp <= 40959 or 63744 <= cp <= 64255
refs = {}

def ref(ch, fn):
    key = (ch, fn)
    if key in refs:
        return refs[key]
    f = FONTS[fn]
    im = Image.new('L', (44, 44), 0)
    dr = ImageDraw.Draw(im)
    dr.text((6, 2), ch, fill=255, font=f)
    b = (np.array(im) > 128).astype(np.float32)
    ys, xs = np.where(b > 0)
    if len(ys) == 0:
        refs[key] = None
        return None
    y0, y1, x0, x1 = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
    crop = b[y0:y1, x0:x1]
    ch_, cw = crop.shape
    s = max(ch_, cw)
    pad = np.zeros((s, s), np.float32)
    oy, ox = ((s - ch_) // 2, (s - cw) // 2)
    pad[oy:oy + ch_, ox:ox + cw] = crop
    n = Image.fromarray((pad * 255).astype(np.uint8)).resize((16, 16), Image.BILINEAR)
    n = (np.array(n) > 128).astype(np.float32).ravel()
    refs[key] = n
    return n

def cell_norm(full, c):
    cy = c % 256 // 16
    cx = c % 256 % 16
    cell = full[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0].astype(np.float32)
    b = (cell > 110).astype(np.float32)
    ys, xs = np.where(b > 0)
    if len(ys) == 0:
        return None
    y0, y1, x0, x1 = (ys.min(), ys.max() + 1, xs.min(), xs.max() + 1)
    crop = b[y0:y1, x0:x1]
    ch_, cw = crop.shape
    s = max(ch_, cw)
    pad = np.zeros((s, s), np.float32)
    oy, ox = ((s - ch_) // 2, (s - cw) // 2)
    pad[oy:oy + ch_, ox:ox + cw] = crop
    n = Image.fromarray((pad * 255).astype(np.uint8)).resize((16, 16), Image.BILINEAR)
    return (np.array(n) > 128).astype(np.float32).ravel()

def cos(a, b):
    n = np.linalg.norm(a) * np.linalg.norm(b)
    return float((a * b).sum() / n) if n > 0 else 0.0

def me(x, y, nbits=6):
    r = 0
    for i in range(nbits):
        r |= (x >> i & 1) << 2 * i | (y >> i & 1) << 2 * i + 1
    return r

def decode(fn, fx, fy):
    full = np.zeros((h, w, 4), np.uint8)
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        if fy:
            by = bh - 1 - by
        if fx:
            bx = bw - 1 - bx
        s = fn(bx, by)
        full[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4] = decode_block(data[s * 16:s * 16 + 16])
    return full

def score_decode(full):
    gscore = 0
    gcnt = 0
    for g in range(128):
        ch = gchar(g)
        if not ch:
            continue
        cn = cell_norm(full, g)
        if cn is None:
            continue
        best = 0.0
        for fn in FONTS:
            r = ref(ch, fn)
            if r is not None:
                best = max(best, cos(cn, r))
        gscore += best
        gcnt += 1
    cscore = 0
    ccnt = 0
    for c, ch in mp.items():
        cn = cell_norm(full, c)
        if cn is None:
            continue
        best = 0.0
        for fn in FONTS:
            r = ref(ch, fn)
            if r is not None:
                best = max(best, cos(cn, r))
        cscore += best
        ccnt += 1
    return (gscore / gcnt, cscore / ccnt)
cands = []
cands.append(('linear', lambda bx, by: by * bw + bx))
cands.append(('linearT', lambda bx, by: bx * bw + by))
cands.append(('morton_xy', lambda bx, by: me(bx, by)))
cands.append(('morton_yx', lambda bx, by: me(by, bx)))
cands.append(('bitrev', lambda bx, by: lambda j: (lambda s: sum(((j >> i & 1) << 11 - i for i in range(12))))(by * bw + bx)))
for T in (8, 16, 32):
    for wi in ('rm', 'mo'):
        for ta in ('rm', 'mo'):
            tcw = bw // T

            def f(bx, by, T=T, wi=wi, ta=ta, tcw=tcw):
                tx = bx // T
                ty = by // T
                lx = bx % T
                ly = by % T
                wi_ = lx + ly * T if wi == 'rm' else me(lx, ly)
                ti_ = tx + ty * tcw if ta == 'rm' else me(tx, ty)
                return ti_ * T * T + wi_
            cands.append(('tile%d_%s_%s' % (T, wi, ta), f))
print('candidates:', len(cands))
results = []
for name, fn in cands:
    for fx in (False, True):
        for fy in (False, True):
            try:
                full = decode(fn, fx, fy)
            except TypeError as e:
                print('FAIL', name, fx, fy, e)
                continue
            gs, cs = score_decode(full)
            results.append((gs + cs, name, fx, fy, gs, cs))
results.sort(reverse=True)
print('\n=== top swizzles by (glyph_order_score + code_order_score) ===')
for r in results[:12]:
    print('  total=%.3f  %-14s fx=%s fy=%s  glyphScore=%.3f codeScore=%.3f' % (r[0], r[1], r[2], r[3], r[4], r[5]))
