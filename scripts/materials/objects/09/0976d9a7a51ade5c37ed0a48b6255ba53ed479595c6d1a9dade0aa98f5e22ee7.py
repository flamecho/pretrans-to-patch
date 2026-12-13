raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
import numpy as np
a = np.asarray(Image.open(_ptp_config.value('input_5227ec074a')), dtype=np.float32) / 255.0

def period(y0, y1, label):
    c = a[y0:y1, :].sum(axis=0)
    c = c - c.mean()
    ac = np.correlate(c, c, 'full')[len(c) - 1:]
    top = sorted(range(4, 40), key=lambda L: -ac[L])[:6]
    print(f'{label} y{y0}-{y1}: top lags {[(L, round(float(ac[L] / ac[0]), 2)) for L in sorted(top)]}')
period(0, 7, 'halfwidth-row0')
period(16, 23, 'ascii-upper')
period(33, 38, 'kana-upper-half')
period(33, 46, 'kana-full')
period(65, 78, 'kanji')
period(97, 110, 'kanji2')
