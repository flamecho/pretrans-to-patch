raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image

def unswz(data, w, h, tw, th, order):
    out = np.zeros((h, w), dtype=np.uint8)
    tx = (w + tw - 1) // tw
    ty = (h + th - 1) // th
    k = 0
    for a in range(ty if order == 'row' else tx):
        for bb in range(tx if order == 'row' else ty):
            by, bx = (a, bb) if order == 'row' else (bb, a)
            for y in range(th):
                for x in range(tw):
                    yy = by * th + y
                    xx = bx * tw + x
                    if yy < h and xx < w and (k < len(data)):
                        out[yy, xx] = data[k]
                    k += 1
    return out
b = open(_ptp_config.value('input_a9a4a97590'), 'rb').read()
version, texCount, dataOffset, dataSize, p4c, p8c, z0 = struct.unpack_from('<IIiiiiI', b, 4)
pal_off = dataOffset + dataSize - 1024
pal = np.frombuffer(b[pal_off:pal_off + 1024], dtype=np.uint8).reshape(256, 4)
row = b[32:64]
eo, eds = struct.unpack_from('<ii', row, 0)
h, w = struct.unpack_from('<2H', row, 24)
px = np.frombuffer(b[dataOffset + eo:dataOffset + eo + eds], dtype=np.uint8)
hp = (h + 7) // 8 * 8
for tw, th, order in [(8, 8, 'row'), (8, 8, 'col'), (32, 8, 'col'), (16, 8, 'row'), (4, 8, 'row')]:
    out = unswz(px, w, hp, tw, th, order)
    rgba = pal[out]
    img2 = Image.frombytes('RGBA', (w, hp), rgba.tobytes())
    bg = Image.new('RGBA', (w, hp), (255, 255, 255, 255))
    bg.alpha_composite(img2)
    fn = f"{_ptp_config.value('input_f10a3eef16')}{tw}x{th}_{order}.png"
    bg.save(fn)
    print('saved', fn)
