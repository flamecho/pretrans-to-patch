raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
d = open(_ptp_config.value('input_c57589d67d'), 'rb').read()
px = d[128:446592]
WT = 512
rows = 1744
out = np.zeros((rows, WT), dtype=np.uint8)
for y in range(rows):
    row = px[y * 256:(y + 1) * 256]
    for i, b in enumerate(row):
        out[y, 2 * i] = b & 15
        out[y, 2 * i + 1] = b >> 4
img = Image.frombytes('L', (WT, rows), (out.astype(np.uint16) * 17).astype(np.uint8).tobytes())
img.crop((0, 0, 512, 256)).save(_ptp_config.value('input_6c60f00e07'))
img.crop((0, 768, 512, 1024)).save(_ptp_config.value('input_6fecfae93c'))
print('saved')
