raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
d = open(_ptp_config.value('input_dc78418cc0'), 'rb').read()
px = d[128:446592]
W, H = (1024, 436)
out = np.zeros((H, W), dtype=np.uint8)
for y in range(H):
    for x in range(W):
        off = (y // 8 * 32 + x // 16) * 128 + y % 8 * 16 + x % 16
        if off < len(px):
            out[y, x] = px[off]
img = Image.frombytes('L', (W, H), out.tobytes())
img.save(_ptp_config.value('input_9132d82429'))
img.crop((0, 0, 128, 64)).resize((1024, 512), Image.NEAREST).save(_ptp_config.value('input_bdf3581e39'))
img.resize((512, 218), Image.NEAREST).save(_ptp_config.value('input_8c4f2bbe4f'))
print('ok')
