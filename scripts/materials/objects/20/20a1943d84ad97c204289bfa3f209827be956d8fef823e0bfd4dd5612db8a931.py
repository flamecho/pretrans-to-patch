raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_30c5bd8992')))
H, W = a.shape
true = np.zeros((H // 2, W * 2), dtype=a.dtype)
true[:, :512] = a[0::2]
true[:, 512:] = a[1::2]
img = Image.frombytes('L', (true.shape[1], true.shape[0]), true.tobytes())
img.save(_ptp_config.value('input_7a380832c3'))
img.crop((0, 0, 128, 64)).resize((1024, 512), Image.NEAREST).save(_ptp_config.value('input_e8fc5f7280'))
print('size', img.size)
