"""Find block swizzle via GLYPH-CLUSTERING metric (4-connected glyph pairs)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_5352e90ca3'))
from cdar import CDAR
import numpy as np
cd = CDAR(_ptp_config.value('input_a6ff26a53f'))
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
print('bw,bh=', bw, bh, 'nb=', nb)
glyph = np.zeros(nb, np.uint8)
for s in range(nb):
    dec = decode_block(data[s * 16:s * 16 + 16])
    lum = dec[:, :, 0].astype(np.float32)
    glyph[s] = 1 if lum.std() > 8 else 0
print('glyph blocks:', int(glyph.sum()), '/', nb)

def me(x, y, nbits=6):
    r = 0
    for i in range(nbits):
        r |= (x >> i & 1) << 2 * i | (y >> i & 1) << 2 * i + 1
    return r

def score(fn, flipx=False, flipy=False):
    grid = np.zeros((bh, bw), np.uint8)
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        if flipy:
            by = bh - 1 - by
        if flipx:
            bx = bw - 1 - bx
        grid[by, bx] = glyph[fn(bx, by)]
    pairs = 0
    for y in range(bh):
        for x in range(bw):
            if grid[y, x]:
                if x + 1 < bw and grid[y, x + 1]:
                    pairs += 1
                if y + 1 < bh and grid[y + 1, x]:
                    pairs += 1
    return pairs

def sw_linear(bx, by):
    return by * bw + bx

def sw_linearT(bx, by):
    return bx * bw + by

def sw_morton_xy(bx, by):
    return me(bx, by)

def sw_morton_yx(bx, by):
    return me(by, bx)

def sw_bitrev(bx, by):
    j = by * bw + bx
    s = 0
    for i in range(12):
        s |= (j >> i & 1) << 11 - i
    return s

def make_tile(T, within, tilearr):
    tcw = bw // T

    def f(bx, by):
        tx = bx // T
        ty = by // T
        lx = bx % T
        ly = by % T
        wi = lx + ly * T if within == 'rm' else me(lx, ly)
        ti = tx + ty * tcw if tilearr == 'rm' else me(tx, ty)
        return ti * T * T + wi
    return f
cands = [('linear', sw_linear), ('linearT', sw_linearT), ('morton_xy', sw_morton_xy), ('morton_yx', sw_morton_yx), ('bitrev', sw_bitrev)]
for T in (8, 16, 32):
    for wi in ('rm', 'mo'):
        for ta in ('rm', 'mo'):
            cands.append(('tile%d_%s_%s' % (T, wi, ta), make_tile(T, wi, ta)))
results = []
for name, fn in cands:
    for fx in (False, True):
        for fy in (False, True):
            sc = score(fn, fx, fy)
            results.append((sc, name, fx, fy))
results.sort(reverse=True)
print('\n=== clustering scores (higher=glyph blocks clustered) ===')
best = results[0]
for sc, name, fx, fy in results[:15]:
    print('  %5d  %-16s flipX=%s flipY=%s' % (sc, name, fx, fy))
print('\nBEST:', best)
_, bestname, bfx, bfy = best
fn = [c for c in cands if c[0] == bestname][0][1]
RAMP = ' .:-=+*#%@'

def show_decoded(fn, fx, fy, c, thr=60):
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
    cy = c % 256 // 16
    cx = c % 256 % 16
    cell = full[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0].astype(np.float32)
    lo, hi = (cell.min(), cell.max())
    if hi > lo:
        cell = (cell - lo) / (hi - lo)
    for y in range(16):
        print(''.join((RAMP[min(9, int(cell[y, x] * 9))] if cell[y, x] * 255 > thr else ' ' for x in range(16))))
import pickle
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
print('\nKnown 14=あ 15=い 20=が 30=ぜ 50=ど  (code-ordering) under BEST swizzle:')
for c in [14, 15, 20, 30, 50]:
    print('--- cell %d (%s) ---' % (c, mp.get(c, '(unk)')))
    show_decoded(fn, bfx, bfy, c)
