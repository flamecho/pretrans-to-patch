raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
import numpy as np
from PIL import Image
sys.path.insert(0, _ptp_config.value('input_5148600856'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_e1b6ac7251'))
b = c.data(2707)
data = b[64:64 + 731136]
W, H = (544, 1344)
arr = np.frombuffer(data, dtype=np.uint8).reshape(H, W)
Image.frombytes('L', (W, H), arr.tobytes()).resize((272, 672)).save(_ptp_config.value('input_5e9fbbadde'))
out = np.zeros((H, W), dtype=np.uint8)
RB = W // 16
for y in range(H):
    base = y // 8 * RB * 128 + y % 8 * 16
    for bx in range(RB):
        out[y, bx * 16:(bx + 1) * 16] = arr[base + bx * 128:base + bx * 128 + 16]
Image.frombytes('L', (W, H), out.tobytes()).resize((272, 672)).save(_ptp_config.value('input_580293802d'))
print('saved')
