raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_34aa3605f9')), dtype=np.float32) / 255.0

def period(y0, y1):
    c = a[y0:y1, :].sum(axis=0)
    c = c - c.mean()
    ac = np.correlate(c, c, 'full')[len(c) - 1:]
    ac /= ac[0]
    best = max(range(6, 33), key=lambda L: ac[L])
    return (best, round(float(ac[best]), 3))
for band in [(0, 8), (8, 16), (16, 32), (32, 64), (64, 128), (128, 256), (256, 436), (436, 600), (600, 800)]:
    p, v = period(*band)
    print(f'rows {band}: dominant period {p} (ac {v})')
