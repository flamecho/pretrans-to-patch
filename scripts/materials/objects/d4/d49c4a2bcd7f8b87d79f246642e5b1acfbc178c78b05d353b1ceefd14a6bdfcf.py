raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image
sys.path.insert(0, _ptp_config.value('input_892180b67e'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_92e2bcf356'))
b = c.data(2707)
data = b[64:]
NG = 5712
out = Image.new('L', (16 * 66, 4 * 130), 30)
g0 = data[:64 * 128]
for k in range(64):
    rec = g0[k * 128:(k + 1) * 128]
    nib = []
    for by in rec:
        nib.append(by >> 4)
        nib.append(by & 15)
    a = np.array(nib, dtype=np.uint8).reshape(16, 16) * 17
    img = Image.frombytes('L', (16, 16), a.tobytes()).resize((96, 96), Image.NEAREST)
    out.paste(img, (k % 16 * 66, k // 16 * 130))
out.save(_ptp_config.value('input_3021147bdd'))
out2 = Image.new('L', (64 * 60, 4 * 130), 30)
for k in range(64):
    rec = g0[k * 128:(k + 1) * 128]
    a = rec.reshape(16, 8)
    img = Image.frombytes('L', (8, 16), a.tobytes()).resize((48, 96), Image.NEAREST)
    out2.paste(img, (k % 16 * 60, k // 16 * 130))
out2.save(_ptp_config.value('input_5f49b094b9'))
print('saved')
