raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_0457812301'), 'rb').read()
px = d[192:446592]
W, H = (1024, 436)

def unswizzle(data, w, h):
    out = bytearray(w * h)
    for y in range(h):
        for x in range(w):
            i = (y // 8 * (w // 16) + x // 16) * 128 + y % 8 * 16 + x % 16
            if i < len(data):
                out[y * w + x] = data[i]
    return bytes(out)
lin = np.frombuffer(unswizzle(px, W, H), dtype=np.uint8).reshape(H, W)
img = Image.frombytes('L', (W, H), lin.tobytes())
img.save(_ptp_config.value('input_f7b6db6740'))
crop = img.crop((0, 0, 128, 96)).resize((1024, 768), Image.NEAREST)
dr = ImageDraw.Draw(crop)
for x in range(0, 129, 16):
    dr.line([(x * 8, 0), (x * 8, 768)], fill=120, width=1)
for y in range(0, 97, 16):
    dr.line([(0, y * 8), (1024, y * 8)], fill=120, width=1)
crop.save(_ptp_config.value('input_14bfb5bcbe'))
print('saved', img.size)
