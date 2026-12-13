raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
d = open(_ptp_config.value('input_d01ae80b48'), 'rb').read()
px = d[128:446592]
W, H = (1024, 872)
RB = W // 16
out = np.zeros((H, W), dtype=np.uint8)
for y in range(H):
    base = y // 8 * RB * 64
    yr = y % 8
    for x in range(W):
        off = base + x // 16 * 64 + yr * 8 + x % 16 // 2
        b = px[off]
        v = b >> 4 if x % 16 % 2 == 0 else b & 15
        out[y, x] = v
img = Image.frombytes('L', (W, H), out.tobytes())
arr = (out.astype(np.uint16) * 17).astype(np.uint8)
img = Image.frombytes('L', (W, H), arr.tobytes())
img.save(_ptp_config.value('input_cb5eb5a58d'))
img.crop((0, 0, 128, 64)).resize((1024, 512), Image.NEAREST).save(_ptp_config.value('input_3877795665'))
print('saved', img.size)
