"""Diagnose decode correctness + atlas ordering via cell occupancy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_dac652f49f'))
from cdar import CDAR
import numpy as np
cd = CDAR(_ptp_config.value('input_f38b86e8c4'))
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
assert len(SINGLES) == 39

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

def decode_page_variant(eid, transpose, swap):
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
        if swap:
            col, row = (row, col)
        src = col * bw + row if transpose else row * bw + col
        blk = data[src * 16:src * 16 + 16]
        full[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4] = decode_block(blk)
    return full

def occupancy(full, thr=110):
    """return list of (cell, inkcount, maxR) for non-empty cells on page 0."""
    res = []
    for c in range(256):
        cy, cx = (c // 16, c % 16)
        cell = full[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0]
        ink = int((cell > thr).sum())
        mx = int(cell.max())
        if ink > 0:
            res.append((c, ink, mx))
    return res
raw = cd.raw(SINGLES[0])
d = zlib.decompress(raw) if raw[0] == 120 else raw
_, dataOff, tc, _, _ = struct.unpack_from('<IIIII', d, 8)
offs = struct.unpack_from('<I', d, dataOff)[0]
eo = dataOff + offs
mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = d[eo:eo + 8]
print('page0 fmt=%d dim=0x%02x swizzle=%d extHdr=%d' % (fmt, dim, swizzle, extHdr))
for transpose in (True, False):
    for swap in (False, True):
        full = decode_page_variant(SINGLES[0], transpose, swap)
        occ = occupancy(full, 110)
        idxs = [c for c, _, _ in occ]
        buckets = [0] * 8
        for c in idxs:
            buckets[c // 32] += 1
        print('transpose=%-5s swap=%-5s | occupied=%3d | buckets(per32)=%s' % (transpose, swap, len(occ), buckets))
        if transpose and (not swap):
            print('   occupied cells:', ' '.join((str(c) for c in idxs)))
            rr = full[:, :, 0].ravel()
            hst = np.histogram(rr, bins=[0, 32, 64, 96, 110, 128, 160, 192, 256])[0]
            print('   R histogram [0-32,32-64,64-96,96-110,110-128,128-160,160-192,192-255]:', list(hst))
