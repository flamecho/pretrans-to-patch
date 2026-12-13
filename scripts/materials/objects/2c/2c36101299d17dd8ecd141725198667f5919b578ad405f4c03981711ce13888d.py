raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_3dafacef70'), 'rb').read()
e0 = d[64:446592]
px = e0[64:]
W, H = (512, 872)

def unswizzle(data, w, h):
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            out[y * w + x] = data[(y // 8 * (w // 16) + x // 16) * 128 + y % 8 * 16 + x % 16]
    return bytes(out)
lin = np.frombuffer(unswizzle(px, W, H), dtype=np.uint8).reshape(H, W)
img = Image.frombytes('L', (W, H), lin.tobytes())
crop = img.crop((0, 0, 96, 64)).resize((960, 640), Image.NEAREST)
dr = ImageDraw.Draw(crop)
for x in range(0, 97, 16):
    dr.line([(x * 10, 0), (x * 10, 640)], fill=120, width=1)
for y in range(0, 65, 16):
    dr.line([(0, y * 10), (960, y * 10)], fill=120, width=1)
for x in range(0, 97, 8):
    dr.line([(x * 10, 0), (x * 10, 640)], fill=60, width=1)
crop.save(_ptp_config.value('input_cd0144fbbb'))
print('saved')
