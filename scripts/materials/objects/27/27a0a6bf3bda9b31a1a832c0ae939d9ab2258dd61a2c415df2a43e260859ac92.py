"""Empirically find the block swizzle: correct decode puts bg blocks at cell EDGES.
Score each candidate swizzle by edge-bg / center-glyph alignment."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_9d9399fb34'))
from cdar import CDAR
import numpy as np
cd = CDAR(_ptp_config.value('input_79c7ce2ad0'))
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
bg = np.zeros(nb, np.uint8)
for s in range(nb):
    blk = data[s * 16:s * 16 + 16]
    dec = decode_block(blk)
    lum = dec[:, :, 0].astype(np.float32)
    if lum.std() < 8:
        bg[s] = 1
print('bg blocks:', int(bg.sum()), '/', nb, '(frac %.2f)' % (bg.sum() / nb))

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

def score_swiz(fn, flipx=False, flipy=False):
    grid = np.zeros((bh, bw), np.uint8)
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        if flipy:
            by = bh - 1 - by
        if flipx:
            bx = bw - 1 - bx
        s = fn(bx, by)
        grid[by, bx] = bg[s]
    sc = 0.0
    for cy in range(16):
        for cx in range(16):
            edge = []
            center = []
            for ly in range(4):
                for lx in range(4):
                    b = grid[cy * 4 + ly, cx * 4 + lx]
                    if ly in (0, 3) or lx in (0, 3):
                        edge.append(b)
                    else:
                        center.append(b)
            edge_bg = np.mean(edge)
            center_bg = np.mean(center)
            sc += edge_bg * (1 - center_bg)
    return sc

def swiz_linear(bx, by):
    return by * bw + bx

def swiz_linearT(bx, by):
    return bx * bw + by

def swiz_morton(bx, by):
    c, r = mdec(by * bw + bx)
    return c * bw + r

def swiz_mortonT(bx, by):
    c, r = mdec(by * bw + bx)
    return r * bw + c

def swiz_vita168(bx, by):
    tx = bx // 16
    ty = by // 8
    lx = bx % 16
    ly = by % 8
    tw = bw // 16
    return (ty * tw + tx) * 128 + ly * 16 + lx

def swiz_vita88(bx, by):
    tx = bx // 8
    ty = by // 8
    lx = bx % 8
    ly = by % 8
    tw = bw // 8
    return (ty * tw + tx) * 64 + ly * 8 + lx

def swiz_vita88b(bx, by):
    tx = by // 8
    ty = bx // 8
    lx = by % 8
    ly = bx % 8
    tw = bw // 8
    return (ty * tw + tx) * 64 + ly * 8 + lx

def swiz_pow2(bx, by):
    j = by * bw + bx
    s = 0
    for i in range(12):
        s |= (j >> i & 1) << 11 - i
    return s
cands = [('linear', swiz_linear), ('linearT', swiz_linearT), ('morton', swiz_morton), ('mortonT', swiz_mortonT), ('vita168', swiz_vita168), ('vita88', swiz_vita88), ('vita88b', swiz_vita88b), ('bitrev', swiz_pow2)]
results = []
for name, fn in cands:
    for fx in (False, True):
        for fy in (False, True):
            sc = score_swiz(fn, fx, fy)
            results.append((sc, name, fx, fy))
results.sort(reverse=True)
print('\n=== swizzle scores (higher=bg at edges, glyph in center) ===')
for sc, name, fx, fy in results[:12]:
    print('  %.1f  %-10s flipX=%s flipY=%s' % (sc, name, fx, fy))
