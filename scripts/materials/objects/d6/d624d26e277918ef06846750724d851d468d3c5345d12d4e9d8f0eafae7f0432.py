raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np, json
from PIL import Image, ImageFont, ImageDraw
a = np.asarray(Image.open(_ptp_config.value('input_474fa9c8a9')))
H, W = a.shape
print('atlas', W, 'x', H)
col = a.astype(np.float32).sum(axis=0)
zeros = [x for x in range(W) if col[x] == 0]
print('zero cols count:', len(zeros), 'first 20:', zeros[:20])
