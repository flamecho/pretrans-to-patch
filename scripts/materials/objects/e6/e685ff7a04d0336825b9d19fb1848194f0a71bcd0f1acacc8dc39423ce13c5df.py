raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image, ImageDraw
d = open(_ptp_config.value('input_3f34d415f5'), 'rb').read()
px = d[128:446592]
WT, HT = (1024, 872)
RB = WT // 16
out = np.zeros((HT, WT), dtype=np.uint8)
for y in range(HT):
    band = y // 8
    yr = y % 8
    base = band * RB * 64
    row = base
    for x in range(WT):
        blk = x // 16
        off = row + blk * 64 + yr * 8 + x % 16 // 2
        b = px[off]
        out[y, x] = b >> 4 if x % 16 % 2 == 0 else b & 15
img = Image.frombytes('L', (WT, HT), (out.astype(np.uint16) * 17).astype(np.uint8).tobytes())
img.save(_ptp_config.value('input_3133f026ac'))
img.crop((0, 0, 256, 128)).resize((1024, 512), Image.NEAREST).save(_ptp_config.value('input_a167d3ab1a'))
print('saved', img.size)
