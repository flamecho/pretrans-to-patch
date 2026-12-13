raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image

def morton8():
    order = []
    for i in range(64):
        x = 0
        y = 0
        for bit in range(3):
            x |= (i >> 2 * bit & 1) << bit
            y |= (i >> 2 * bit + 1 & 1) << bit
        order.append((y, x))
    return order

def unswz(data, w, h, mode):
    out = np.zeros((h, w), dtype=np.uint8)
    tx = (w + 7) // 8
    ty = (h + 7) // 8
    mo = morton8()
    k = 0
    for by in range(ty):
        for bx in range(tx):
            if mode == 'morton':
                for y, x in mo:
                    yy = by * 8 + y
                    xx = bx * 8 + x
                    if yy < h and xx < w and (k < len(data)):
                        out[yy, xx] = data[k]
                    k += 1
            else:
                for y in range(8):
                    for x in range(8):
                        yy = by * 8 + y
                        xx = bx * 8 + x
                        if yy < h and xx < w and (k < len(data)):
                            out[yy, xx] = data[k]
                        k += 1
    return out
b = open(_ptp_config.value('input_8963822582'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
row = b[32:64]
eo, eds = struct.unpack_from('<ii', row, 0)
h, w = struct.unpack_from('<2H', row, 24)
px = np.frombuffer(b[dataOffset + eo:dataOffset + eo + eds], dtype=np.uint8)
hp = (h + 7) // 8 * 8
for mode in ('morton', 'row8'):
    out = unswz(px, w, hp, mode)
    rgba = pal[out]
    img2 = Image.frombytes('RGBA', (w, hp), rgba.tobytes())
    bg = Image.new('RGBA', (w, hp), (255, 255, 255, 255))
    bg.alpha_composite(img2)
    fn = f"{_ptp_config.value('input_d9f176d688')}{mode}.png"
    bg.save(fn)
    print('saved', fn)
