raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
import numpy as np
a = np.asarray(Image.open(_ptp_config.value('input_8c0316b4fa')), dtype=np.float32)
H, W = a.shape
blanks = []
for r in range(H // 16):
    for c in range(64):
        blk = a[r * 16:(r + 1) * 16, c * 8:(c + 1) * 8]
        ink = (blk > 40).sum()
        if ink <= 1:
            blanks.append((r, c))
print('blank 8x16 cells:', len(blanks))
print(blanks[:40])
b2 = []
for r in range(4):
    for c in range(64):
        blk = a[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8]
        ink = (blk > 40).sum()
        if ink <= 1:
            b2.append((r, c))
print('blank 8x8 cells (rows0-3):', b2)
