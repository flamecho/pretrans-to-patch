raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
a = np.asarray(Image.open(_ptp_config.value('input_6cabe3c42d')))
H, W = a.shape
col = a.astype(np.float32).sum(axis=0)
gutters = set((x for x in range(W) if col[x] == 0))
bands = []
for r in range(H // 16):
    y0, y1 = (r * 16, (r + 1) * 16)
    sub = a[y0:y1]
    c = sub.astype(np.float32).sum(axis=0)
    g = set((x for x in range(W) if c[x] == 0))
    cells = []
    x = 0
    while x < W:
        if x in g:
            x += 1
            continue
        x2 = x
        while x2 < W and x2 not in g:
            x2 += 1
        cells.append((x, x2))
        x = x2
    bands.append(cells)
    if r < 12:
        print(f'row {r}: {len(cells)} cells:', [(s, e - s) for s, e in cells[:20]])
import json
json.dump(bands, open(_ptp_config.value('input_bae93eac0f'), 'w'))
print('total bands', len(bands))
