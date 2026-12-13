raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, _ptp_config.value('input_927cc32023'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_3ec623036c'))
b = c.data(2707)
data = b[64:]
out = Image.new('L', (16 * 66, 4 * 130), 30)
for k in range(64):
    rec = np.frombuffer(data[k * 128:(k + 1) * 128], dtype=np.uint8)
    nib = []
    for by in rec:
        nib.append(by >> 4)
        nib.append(by & 15)
    a = np.array(nib, dtype=np.uint8).reshape(16, 16) * 17
    img = Image.frombytes('L', (16, 16), a.tobytes()).resize((96, 96), Image.NEAREST)
    out.paste(img, (k % 16 * 66, k // 16 * 130))
out.save(_ptp_config.value('input_25ad4287b2'))
out2 = Image.new('L', (16 * 60, 4 * 130), 30)
for k in range(64):
    rec = np.frombuffer(data[k * 128:(k + 1) * 128], dtype=np.uint8).reshape(16, 8)
    img = Image.frombytes('L', (8, 16), rec.tobytes()).resize((48, 96), Image.NEAREST)
    out2.paste(img, (k % 16 * 60, k // 16 * 130))
out2.save(_ptp_config.value('input_a1dc55ecfa'))
print('saved')
