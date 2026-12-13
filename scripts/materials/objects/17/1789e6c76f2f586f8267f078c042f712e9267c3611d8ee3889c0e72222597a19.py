raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_961b44c772'), 'rb').read()
e0 = d[64:446592]
px = e0[64:]
W, H = (512, 872)

def unswizzle_morton(data, w, h):
    """PSP 8bpp: 16x8 blocks, each block = 4 sub-blocks 8x8 (TL,TR,BL,BR)"""
    out = bytearray(w * h)
    rowblocks = w // 16
    for y in range(h):
        for x in range(w):
            blk = y // 8 * rowblocks + x // 16
            sub = y % 8 // 4 * 2 + x % 16 // 8
            off = blk * 128 + sub * 64 + y % 4 * 8 + x % 8
            out[y * w + x] = data[off]
    return bytes(out)
lin = np.frombuffer(unswizzle_morton(px, W, H), dtype=np.uint8).reshape(H, W)
img = Image.frombytes('L', (W, H), lin.tobytes())
img.save(_ptp_config.value('input_b97eccc72b'))
crop = img.crop((0, 0, 96, 64)).resize((960, 640), Image.NEAREST)
dr = ImageDraw.Draw(crop)
for x in range(0, 97, 16):
    dr.line([(x * 10, 0), (x * 10, 640)], fill=120, width=1)
for y in range(0, 65, 16):
    dr.line([(0, y * 10), (960, y * 10)], fill=120, width=1)
crop.save(_ptp_config.value('input_4989a2541f'))
print('saved')
