raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image

def unswz_tiles(data, w, h, tw=32, th=8):
    out = np.zeros((h, w), dtype=np.uint8)
    tx = (w + tw - 1) // tw
    ty = (h + th - 1) // th
    k = 0
    for by in range(ty):
        for bx in range(tx):
            for y in range(th):
                for x in range(tw):
                    yy = by * th + y
                    xx = bx * tw + x
                    if yy < h and xx < w and (k < len(data)):
                        out[yy, xx] = data[k]
                    k += 1
    return out
b = open(_ptp_config.value('input_9b70035a3d'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
row = b[32:64]
eo, eds = struct.unpack_from('<ii', row, 0)
h, w = struct.unpack_from('<2H', row, 24)
px = np.frombuffer(b[dataOffset + eo:dataOffset + eo + eds], dtype=np.uint8)
hp = (h + 7) // 8 * 8
out = unswz_tiles(px, w, hp)
Image.frombytes('L', (w, hp), out.tobytes()).save(_ptp_config.value('input_2a7b2e7baa'))
rgba = pal[out]
img2 = Image.frombytes('RGBA', (w, hp), rgba.tobytes())
bg = Image.new('RGBA', (w, hp), (255, 255, 255, 255))
bg.alpha_composite(img2)
bg.save(_ptp_config.value('input_2d6ad0995a'))
print('saved', w, hp)
