raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_f63e077a17')), dtype=np.float32) / 255.0
H, W = a.shape
col = a.sum(axis=0)
row = a.sum(axis=1)
best = None
for ox in range(16):
    gut = col[[(ox + 16 * i) % W for i in range(W // 16)]].mean()
    if best is None or gut < best[1]:
        best = (ox, gut)
print('best x-origin', best)
besty = None
for oy in range(16):
    gut = row[[(oy + 16 * i) % H for i in range(H // 16)]].mean()
    if besty is None or gut < besty[1]:
        besty = (oy, gut)
print('best y-origin', besty)
ox = best[0]
oy = besty[0]
v = col[[(ox + 16 * i) % W for i in range(W // 16)]].mean()
h = row[[(oy + 16 * i) % H for i in range(H // 16)]].mean()
print(f'gutter ink at best: v={v:.1f} h={h:.1f}; overall mean col={col.mean():.1f} row={row.mean():.1f}')
