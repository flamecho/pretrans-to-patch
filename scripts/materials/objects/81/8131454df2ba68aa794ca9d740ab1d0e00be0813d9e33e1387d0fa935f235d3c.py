raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_a66fce395e')), dtype=np.float32) / 255.0
H, W = a.shape
sims = []
for r in range(0, 54):
    for c in range(32):
        cell = a[r * 16:(r + 1) * 16, c * 16:(c + 1) * 16]
        L = cell[:, :8]
        R = cell[:, 8:]
        d = np.abs(L - R).mean()
        sims.append(d)
sims = np.array(sims)
print('mean L-R diff per cell:', sims.mean().round(3))
print('cells with diff<0.02 (near identical):', (sims < 0.02).sum(), '/', len(sims))
sims2 = []
for r in range(0, 54):
    for c in range(64):
        cell = a[r * 16:(r + 1) * 16, c * 8:(c + 1) * 8]
        nxt = a[r * 16:(r + 1) * 16, (c + 1) * 8:(c + 2) * 8] if (c + 1) * 8 < W else None
        if nxt is not None:
            sims2.append(np.abs(cell - nxt).mean())
print('mean adjacent-8px-cell diff:', np.mean(sims2).round(3))
