raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_ed789ecfa5'), 'rb').read()
px = d[128:446592]
W, H = (1024, 436)
RB = W // 16
out = np.zeros((H, W), dtype=np.uint8)

def get(y, x):
    band = y // 8
    if band < 54:
        off = (band * RB + x // 16) * 128 + y % 8 * 16 + x % 16
    else:
        off = 54 * RB * 128 + x // 16 * 64 + y % 4 * 16 + x % 16
    return px[off] if off < len(px) else 0
for y in range(H):
    for x in range(W):
        out[y, x] = get(y, x)
img = Image.frombytes('L', (W, H), out.tobytes())
img.save(_ptp_config.value('input_70a341f306'))
img.crop((0, 0, 128, 64)).resize((1024, 512), Image.NEAREST).save(_ptp_config.value('input_eba9b76751'))
print('saved', img.size)
