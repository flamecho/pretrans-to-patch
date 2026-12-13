raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
img = Image.open(_ptp_config.value('input_36dde0f90c'))
a = np.asarray(img, dtype=np.float32) / 255.0
reg = a[16:400, :]
colink = reg.sum(axis=0)
c = colink - colink.mean()
ac = np.correlate(c, c, 'full')[len(c) - 1:]
ac /= ac[0]
peaks = [(lag, ac[lag]) for lag in range(8, 40) if ac[lag] == max(ac[max(8, lag - 2):lag + 3])]
print('autocorr peaks (pitch candidates):')
for lag, v in peaks:
    print(f'  lag {lag}: {v:.3f}')
rowink = a[:, 8:504].sum(axis=1)
c2 = rowink - rowink.mean()
ar = np.correlate(c2, c2, 'full')[len(c2) - 1:]
ar /= ar[0]
rpeaks = [(lag, ar[lag]) for lag in range(8, 40) if ar[lag] == max(ar[max(8, lag - 2):lag + 3])]
print('row peaks:')
for lag, v in rpeaks:
    print(f'  lag {lag}: {v:.3f}')
print('col ink[0:64]:', np.round(colink[:64], 1).astype(int).tolist())
