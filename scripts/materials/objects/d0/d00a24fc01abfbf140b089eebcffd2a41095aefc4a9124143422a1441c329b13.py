"""Full pages at 2x for the 256-byte-tile swizzle family (4x4 / 8x2 / 16x1 blocks)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
src = open(_ptp_config.value('input_5ca3aa7426'), encoding='utf-8').read()
cut = src.index('# render strip')
exec(compile(src[:cut], 'swiz_visual_core', 'exec'))
import numpy as np
from PIL import Image, ImageDraw
for tw, th in [(16, 1), (2, 8), (1, 16), (32, 1)]:
    for within in ('lin', 'mort', 'mortT'):
        add('t%dx%d_%s_lin' % (tw, th, within), tile_place(tw, th, within, 'lin'))
NAMES = ['t4x4_mort_lin', 't4x4_mortT_lin', 't4x4_lin_lin', 't8x2_mort_lin', 't8x2_mortT_lin', 't16x1_mort_lin', 't16x1_mortT_lin', 't2x8_mort_lin', 't32x1_mort_lin', 't32x1_mortT_lin', 't1x16_mort_lin', 't1x16_mortT_lin']
Z = 2
S = 256 * Z
per_row = 3
rows = (len(NAMES) + per_row - 1) // per_row
img = Image.new('L', (per_row * (S + 8) + 100, rows * (S + 18) + 10), 40)
dr = ImageDraw.Draw(img)
for i, name in enumerate(NAMES):
    if name not in cands:
        print('missing', name)
        continue
    page = render_place(cands[name][0])
    im = Image.fromarray(page[:, :, 3], 'L').resize((S, S), Image.NEAREST)
    r, cidx = (i // per_row, i % per_row)
    x = 95 + cidx * (S + 8)
    y = 5 + r * (S + 18)
    img.paste(im, (x, y))
    dr.text((2, y + S // 2), '%d %s' % (i, name[:15]), fill=255)
img.save(_ptp_config.value('input_2b906c807b'))
print('wrote tile256.png', img.size)
