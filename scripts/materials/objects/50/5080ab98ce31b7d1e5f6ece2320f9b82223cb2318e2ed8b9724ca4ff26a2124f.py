raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import numpy as np
from PIL import Image
ink = np.load(_ptp_config.value('input_cd250ecb9c'))

def sheet(idx_list, cols=8, scale=8, out='sheet.png'):
    rows = (len(idx_list) + cols - 1) // cols
    im = Image.new('L', (cols * 17 * scale, rows * 17 * scale), 40)
    px = im.load()
    for k, idx in enumerate(idx_list):
        r, c = divmod(k, cols)
        g = ink[idx]
        for y in range(16):
            for x in range(16):
                v = int(g[y, x] * 255)
                for dy in range(scale):
                    for dx in range(scale):
                        px[c * 17 * scale + x * scale + dx, r * 17 * scale + y * scale + dy] = v
    im.save(out)
sheet(list(range(32)), out=_ptp_config.value('input_004bd6d81a'))
sheet(list(range(64, 96)), out=_ptp_config.value('input_13da11995f'))
print('ok')
