"""Pick swizzle by GLYPH-CENTERING coherence (no fonts needed).
Correct decode -> each cell's ink is concentrated centrally, not at borders."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_87805fbd80'))
from cdar import CDAR
import numpy as np
cd = CDAR(_ptp_config.value('input_edc3f33d00'))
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

def me(x, y, nbits=6):
    r = 0
    for i in range(nbits):
        r |= (x >> i & 1) << 2 * i | (y >> i & 1) << 2 * i + 1
    return r

def coherence(fn, fx, fy):
    tot = 0.0
    cnt = 0
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        if fy:
            by = bh - 1 - by
        if fx:
            bx = bw - 1 - bx
        s = fn(bx, by)
        blk = data[s * 16:s * 16 + 16]
        dec = decode_block(blk)[:, :, 0]
        ink = int((dec > 110).sum())
        if ink == 0:
            continue
        lby = by % 4
        lbx = bx % 4
        if lby in (1, 2) and lbx in (1, 2):
            tot += 1.0
        cnt += 1.0
    return tot / cnt if cnt else 0.0
cands = []
cands.append(('linear', lambda bx, by: by * bw + bx))
cands.append(('linearT', lambda bx, by: bx * bw + by))
cands.append(('morton_xy', lambda bx, by: me(bx, by)))
cands.append(('morton_yx', lambda bx, by: me(by, bx)))
cands.append(('bitrev', lambda bx, by: (lambda j: sum(((j >> i & 1) << 11 - i for i in range(12))))(by * bw + bx)))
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
results = []
for name, fn in cands:
    for fx in (False, True):
        for fy in (False, True):
            results.append((coherence(fn, fx, fy), name, fx, fy))
results.sort(reverse=True)
print('=== glyph-centering coherence (higher=glyphs inside cells) ===')
for r in results[:15]:
    print('  %.3f  %-14s fx=%s fy=%s' % (r[0], r[1], r[2], r[3]))
