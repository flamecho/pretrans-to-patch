raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
import numpy as np
img = Image.open(_ptp_config.value('input_4f9e8e1961'))
a = np.asarray(img, dtype=np.float32) / 255.0
H, W = a.shape
rowink = a.sum(axis=1)
colink = a.sum(axis=0)
print('=== row ink profile (y: ink) ===')
for y in range(0, 130):
    v = int(rowink[y])
    print(f'{y:4d} {v:6.0f} ' + '#' * (v // 600))
