"""Visually brute-force the Vita GXT BC3 block swizzle for page 0.
Decode all 4096 blocks once, then for each candidate swizzle place blocks
and render the full 256x256 page (alpha channel). Stack candidates in one PNG.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib
sys.path.insert(0, _ptp_config.value('input_0b6bc2d79b'))
from cdar import CDAR
import numpy as np
from PIL import Image, ImageDraw
cd = CDAR(_ptp_config.value('input_38c9afdc65'))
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
EID = SINGLES[0]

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
raw = cd.raw(EID)
d = zlib.decompress(raw) if raw[0] == 120 else raw
_, dataOff, tc, _, _ = struct.unpack_from('<IIIII', d, 8)
offs = struct.unpack_from('<I', d, dataOff)[0]
eo = dataOff + offs
hdr = d[eo:eo + 8]
W = 1 << (hdr[2] & 15)
H = 1 << ((hdr[2] & 240) >> 4)
p = eo + 8
if hdr[7] > 0:
    p += struct.unpack_from('<I', d, p)[0]
bw, bh = (W // 4, H // 4)
NB = bw * bh
blocks = [d[p + k * 16:p + k * 16 + 16] for k in range(NB)]
print('entry', EID, 'hdr bytes', hdr.hex(), 'w,h', W, H, 'blocks', NB)
decoded = np.zeros((NB, 4, 4, 4), np.uint8)
for j in range(NB):
    decoded[j] = decode_block(blocks[j])
print('blocks decoded')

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

def render_place(place):
    """place: list/array of length NB; place[j] = raster linear index (row*bw+col)"""
    img = np.zeros((H, W, 4), np.uint8)
    for j in range(NB):
        q = place[j]
        r, c = (q // bw, q % bw)
        if 0 <= r < bh and 0 <= c < bw:
            img[r * 4:r * 4 + 4, c * 4:c * 4 + 4] = decoded[j]
    return img
cands = {}

def add(name, placefn):
    pl = np.array([placefn(j) for j in range(NB)], dtype=np.int64)
    inrange = ((pl >= 0) & (pl < NB)).sum()
    cands[name] = (pl, inrange)
add('lin', lambda j: j)
add('linT', lambda j: j % bw * bw + j // bw)
add('mFcr', lambda j: (lambda cr: cr[1] * bw + cr[0])(mdec(j)))
add('mFrc', lambda j: (lambda cr: cr[0] * bw + cr[1])(mdec(j)))

def rf_mT(q):
    c, r = mdec(q)
    return c * bw + r

def rf_m(q):
    c, r = mdec(q)
    return r * bw + c

def inv_place(rffn):
    pl = np.zeros(NB, dtype=np.int64)
    for q in range(NB):
        j = rffn(q)
        if 0 <= j < NB:
            pl[j] = q
    return pl
cands['mR_T'] = (inv_place(rf_mT), NB)
cands['mR'] = (inv_place(rf_m), NB)

def tile_place(tw, th, within, tiles):
    TW = bw // tw
    THt = bh // th

    def place(j):
        t, k = divmod(j, tw * th)
        if tiles == 'lin':
            ty, tx = divmod(t, TW)
        elif tiles == 'mort':
            c2, r2 = mdec(t)
            ty, tx = (r2, c2)
        else:
            c2, r2 = mdec(t)
            ty, tx = (c2, r2)
        if ty >= THt or tx >= TW:
            return -1
        if within == 'lin':
            ky, kx = divmod(k, tw)
        elif within == 'mort':
            c2, r2 = mdec(k)
            ky, kx = (r2, c2)
        else:
            c2, r2 = mdec(k)
            ky, kx = (c2, r2)
        if ky >= th or kx >= tw:
            return -1
        return (ty * th + ky) * bw + (tx * tw + kx)
    return place
for tw, th in [(8, 2), (4, 2), (2, 2), (4, 4), (8, 8), (4, 8), (8, 4), (16, 2)]:
    for within in ('lin', 'mort', 'mortT'):
        for tiles in ('lin', 'mort', 'mortT'):
            if within != 'lin' and tw != th:
                continue
            if tiles != 'lin' and (TW := (bw // tw)) != (THt := (bh // th)):
                pass
            name = 't%dx%d_%s_%s' % (tw, th, within, tiles)
            try:
                add(name, tile_place(tw, th, within, tiles))
            except Exception:
                pass
print('candidates:', len(cands))
for name, (pl, inrange) in cands.items():
    print('  %-22s inrange=%d/%d' % (name, inrange, NB))
SCALE = 1
CELLH = H * SCALE + 14
names = list(cands.keys())
img = Image.new('L', (W * SCALE + 90, CELLH * len(names) + 10), 40)
dr = ImageDraw.Draw(img)
for i, name in enumerate(names):
    pl, _ = cands[name]
    page = render_place(pl)
    a = page[:, :, 3]
    im = Image.fromarray(a, 'L').resize((W * SCALE, H * SCALE), Image.NEAREST)
    y = 5 + i * CELLH
    img.paste(im, (88, y))
    dr.text((2, y + H * SCALE // 2), '%2d %s' % (i, name[:11]), fill=255)
    dr.line([(88, y - 3), (88 + W * SCALE, y - 3)], fill=60)
img.save(_ptp_config.value('input_2a3099243e'))
print('wrote swiz_strip.png  size', img.size)
