raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_1cfa2574b9')), dtype=np.float32)
H, W = a.shape
sims = []
for r in range(20):
    for c in range(0, 63):
        A = a[r * 16:(r + 1) * 16, c * 8:c * 8 + 7]
        B = a[r * 16:(r + 1) * 16, (c + 1) * 8:(c + 1) * 8 + 7]
        sims.append(np.abs(A - B).mean())
sims = np.array(sims)
print('adjacent-cell mean diff:', sims.mean().round(2), 'identical(<1):', (sims < 1).sum(), '/', len(sims))
sims2 = []
for r in range(20):
    for c in range(0, 62):
        A = a[r * 16:(r + 1) * 16, c * 8:c * 8 + 7]
        B = a[r * 16:(r + 1) * 16, (c + 2) * 8:(c + 2) * 8 + 7]
        sims2.append(np.abs(A - B).mean())
print('skip-one mean diff:', np.mean(sims2).round(2))
