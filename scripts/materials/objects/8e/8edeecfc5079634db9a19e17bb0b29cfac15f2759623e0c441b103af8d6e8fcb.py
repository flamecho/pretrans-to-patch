raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, numpy as np
sys.path.insert(0, _ptp_config.value('input_cecbe64ff5'))
from cdar import CDAR
cd = CDAR(_ptp_config.value('input_4bc9c8b06b'))

def load_l8(eid):
    raw = cd.raw(eid)
    d = zlib.decompress(raw) if raw[0] == 120 else raw
    fileSize, dataOffset, texCount, unk1, unk2 = struct.unpack_from('<IIIII', d, 8)
    offs = struct.unpack_from('<%dI' % texCount, d, dataOffset)
    eo = dataOffset + offs[0]
    mipUnk, fmt, dim, zero0, swizzle, unk3, unk4, extHdr = d[eo:eo + 8]
    w = 1 << (dim & 15)
    h = 1 << ((dim & 240) >> 4)
    dataPos = eo + 8 + (struct.unpack_from('<I', d, eo + 8)[0] if extHdr > 0 else 0)
    return (np.frombuffer(d[dataPos:dataPos + w * h], dtype=np.uint8), w, h)

def deswizzle_l8(src, w, h):
    tile = 32
    tx = w // tile
    ty = h // tile
    out = np.zeros(w * h, dtype=src.dtype)
    for tyi in range(ty):
        for txi in range(tx):
            for y in range(tile):
                for x in range(tile):
                    off = 0
                    for i in range(5):
                        off |= (y >> i & 1) << 2 * i
                        off |= (x >> i & 1) << 2 * i + 1
                    file_idx = (tyi * tx + txi) * tile * tile + off
                    lin = (tyi * tile + y) * w + (txi * tile + x)
                    out[lin] = src[file_idx]
    return out.reshape(h, w)

def overview(a, cols=64, thr=32):
    h, w = a.shape
    rows = int(cols * w / h / 2.0) + 1
    for ry in range(rows):
        line = ''
        for rx in range(cols):
            x0 = int(rx * w / cols)
            x1 = max(x0 + 1, int((rx + 1) * w / cols))
            y0 = int(ry * h / rows)
            y1 = max(y0 + 1, int((ry + 1) * h / rows))
            v = a[y0:y1, x0:x1].mean()
            line += '#' if v > thr else ' '
        print(line.rstrip())
a, w, h = load_l8(25)
print('raw shape', a.shape, 'max', int(a.max()))
b = deswizzle_l8(a, w, h)
print('--- deswizzled overview (thr 32) ---')
overview(b, 64, 32)
print('\n--- deswizzled top-left 64x64 (thr 32) ---')
sub = b[0:64, 0:64]
for yy in range(0, 64, 2):
    print(''.join(('#' if sub[yy, xx] > 32 else '+' if sub[yy, xx] > 8 else ' ' for xx in range(0, 64, 2))))
