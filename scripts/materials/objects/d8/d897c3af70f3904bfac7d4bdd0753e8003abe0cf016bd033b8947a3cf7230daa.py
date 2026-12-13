raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_e8d70cd219'), 'rb').read()
e0 = d[64:446592]
px = e0[64:]
W, H = (256, 1744)

def unswizzle(data, w, h):
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            out[y * w + x] = data[(y // 8 * (w // 16) + x // 16) * 128 + y % 8 * 16 + x % 16]
    return bytes(out)
lin = np.frombuffer(unswizzle(px, W, H), dtype=np.uint8).reshape(H, W)
img = Image.frombytes('L', (W, H), lin.tobytes())
img.save(_ptp_config.value('input_710036b61c'))
crop = img.crop((0, 0, 64, 64)).resize((640, 640), Image.NEAREST)
dr = ImageDraw.Draw(crop)
for x in range(0, 65, 16):
    dr.line([(x * 10, 0), (x * 10, 640)], fill=120, width=1)
for y in range(0, 65, 16):
    dr.line([(0, y * 10), (640, y * 10)], fill=120, width=1)
crop.save(_ptp_config.value('input_0b011e0cf2'))
print('saved', img.size)
