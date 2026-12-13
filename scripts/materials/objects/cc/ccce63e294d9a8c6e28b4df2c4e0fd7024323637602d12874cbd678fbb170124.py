"""Zoom view: top-left 128x128 crop, 3x, for top candidates. Side-by-side."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
src = open(_ptp_config.value('input_cc00ee99be'), encoding='utf-8').read()
cut = src.index('# render strip')
exec(compile(src[:cut], 'swiz_visual_core', 'exec'))
import numpy as np
from PIL import Image, ImageDraw
pl = cands['lin'][0]
page = render_place(pl)
a = page[:, :, 3]
print('alpha histogram:')
hist, _ = np.histogram(a, bins=[0, 1, 32, 64, 128, 192, 224, 255, 256])
print(' ', list(zip(['0', '1-31', '32-63', '64-127', '128-191', '192-223', '224-254', '255'], hist.tolist())))
print('alpha mean', a.mean(), ' color lum mean', page[:, :, :3].mean())
NAMES = ['t16x2_lin_mortT', 't8x2_lin_mort', 't4x8_lin_mortT', 't8x2_lin_mortT', 't16x2_lin_lin', 'mFcr', 'mFrc', 'lin', 'mR_T', 't4x4_mort_lin']
Z = 3
CW = 128 * Z
per_row = 2
rows = (len(NAMES) + per_row - 1) // per_row
img = Image.new('L', (per_row * (CW + 8) + 100, rows * (CW + 18) + 10), 40)
dr = ImageDraw.Draw(img)
for i, name in enumerate(NAMES):
    if name not in cands:
        continue
    page = render_place(cands[name][0])
    crop = page[0:128, 0:128, 3]
    im = Image.fromarray(crop, 'L').resize((CW, CW), Image.NEAREST)
    r, cidx = (i // per_row, i % per_row)
    x = 95 + cidx * (CW + 8)
    y = 5 + r * (CW + 18)
    img.paste(im, (x, y))
    dr.text((2, y + CW // 2), '%d %s' % (i, name[:14]), fill=255)
img.save(_ptp_config.value('input_74c2e78dfb'))
print('wrote swiz_zoom.png', img.size)
