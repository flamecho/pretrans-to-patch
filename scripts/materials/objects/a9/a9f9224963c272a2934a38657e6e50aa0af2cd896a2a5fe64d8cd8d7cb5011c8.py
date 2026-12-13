raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image
b = open(_ptp_config.value('input_a339c96980'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
row = b[32:64]
eo, eds = struct.unpack_from('<ii', row, 0)
h, w = struct.unpack_from('<2H', row, 24)
px = np.frombuffer(b[dataOffset + eo:dataOffset + eo + eds], dtype=np.uint8)
hp = (h + 7) // 8 * 8
mo = []
for i in range(64):
    x = 0
    y = 0
    for bit in range(3):
        x |= (i >> 2 * bit & 1) << bit
        y |= (i >> 2 * bit + 1 & 1) << bit
    mo.append((y, x))
mo_swap = [(x, y) for y, x in mo]
out = np.zeros((hp, w), dtype=np.uint8)
k = 0
tx = (w + 7) // 8
ty = (hp + 7) // 8
for by in range(ty):
    for bx in range(tx):
        for y, x in mo_swap:
            yy = by * 8 + y
            xx = bx * 8 + x
            if yy < hp and xx < w and (k < len(px)):
                out[yy, xx] = px[k]
            k += 1
rgba = pal[out]
img2 = Image.frombytes('RGBA', (w, hp), rgba.tobytes())
bg = Image.new('RGBA', (w, hp), (255, 255, 255, 255))
bg.alpha_composite(img2)
bg.save(_ptp_config.value('input_2b2c18b036'))
print('saved')
