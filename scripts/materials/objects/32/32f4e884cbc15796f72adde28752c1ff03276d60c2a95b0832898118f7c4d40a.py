"""Render first atlas cells as ASCII to read glyphs directly (morton_T decode).
Glyph-ordering hypothesis: cell g == glyph g == charlist2768[g] (0=あ,1=い,2=う,...)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, pickle
sys.path.insert(0, _ptp_config.value('input_da2e5a9f5c'))
from cdar import CDAR
import numpy as np
cd = CDAR(_ptp_config.value('input_540e21beaa'))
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

def decode_mT(eid):
    raw = cd.raw(eid)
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
    full = np.zeros((h, w, 4), np.uint8)
    for outb in range(nb):
        by = outb // bw
        bx = outb % bw
        col, row = mdec(by * bw + bx)
        src = col * bw + row
        full[by * 4:by * 4 + 4, bx * 4:bx * 4 + 4] = decode_block(data[src * 16:src * 16 + 16])
    return full
RAMP = ' .:-=+*#%@'

def cell_ascii(full, c, scale=1, thr=40):
    cy = c % 256 // 16
    cx = c % 256 % 16
    cell = full[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16, 0].astype(np.float32)
    lo, hi = (cell.min(), cell.max())
    if hi > lo:
        cell = (cell - lo) / (hi - lo)
    if scale > 1:
        im = Image.fromarray((cell * 255).astype(np.uint8)).resize((16 * scale, 16 * scale), Image.NEAREST)
        cell = np.array(im).astype(np.float32) / 255
    for y in range(cell.shape[0]):
        print(''.join((RAMP[min(9, int(cell[y, x] * 9))] if cell[y, x] * 255 > thr else ' ' for x in range(cell.shape[1]))))
from PIL import Image
full = decode_mT(SINGLES[0])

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
        return '?'
mp = pickle.load(open('h1_mapH.pkl', 'rb'))['mapping']
print('Cell 0..15  (glyph-ordering expects charlist2768[0..15] = あいうえおかきくけこさしすせそたちつてとなにぬねの)')
for c in range(16):
    print('\n--- cell %d | glyph-order: %s | code-order: %s ---' % (c, gchar(c), mp.get(c, '(none)')))
    cell_ascii(full, c)
