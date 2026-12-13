raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
import numpy as np
from PIL import Image
sys.path.insert(0, _ptp_config.value('input_fe25b24496'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_40ca9e2b1f'))
b = c.data(2707)
print('size', len(b))
data = b[64:64 + 731136]
W, H = (544, 1344)
arr = np.frombuffer(data, dtype=np.uint8).reshape(H, W)
Image.frombytes('L', (W, H), arr.tobytes()).resize((272, 672)).save(_ptp_config.value('input_1b8731fd33'))
out = np.zeros((H, W), dtype=np.uint8)
RB = W // 16
for y in range(H):
    for x in range(W):
        out[y, x] = arr[(y // 8 * RB + x // 16) * 128 + y % 8 * 16 + x % 16]
Image.frombytes('L', (W, H), out.tobytes()).resize((272, 672)).save(_ptp_config.value('input_78bffc7ef3'))
print('saved')
