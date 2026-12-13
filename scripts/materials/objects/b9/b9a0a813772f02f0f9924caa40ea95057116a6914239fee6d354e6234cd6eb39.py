raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
import numpy as np
a = np.asarray(Image.open(_ptp_config.value('input_5a167df69a')), dtype=np.float32)
for col in [34, 35, 36, 37, 38]:
    blk = a[0:8, col * 8:(col + 1) * 8]
    ink = (blk > 40).sum()
    print(f'row0 col{col}: ink={ink:.0f}')
for y in range(8):
    s = ''
    for c in range(32, 40):
        blk = a[y, c * 8:(c + 1) * 8]
        s += ''.join(('#' if v > 128 else '+' if v > 40 else '.' for v in blk))
    print(s)
