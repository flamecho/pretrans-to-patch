raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_091aed9195')))
H, W = a.shape
nb = H // 8
even = np.concatenate([a[k * 8:(k + 1) * 8] for k in range(0, nb, 2)], axis=0)
odd = np.concatenate([a[k * 8:(k + 1) * 8] for k in range(1, nb, 2)], axis=0)
h = min(len(even), len(odd))
true = np.concatenate([even[:h], odd[:h]], axis=1)
img = Image.frombytes('L', (true.shape[1], true.shape[0]), true.tobytes())
img.save(_ptp_config.value('input_e7b14b8222'))
img.crop((0, 0, 128, 48)).resize((1024, 384), Image.NEAREST).save(_ptp_config.value('input_09e6b4b804'))
print('rebuilt size', img.size)
