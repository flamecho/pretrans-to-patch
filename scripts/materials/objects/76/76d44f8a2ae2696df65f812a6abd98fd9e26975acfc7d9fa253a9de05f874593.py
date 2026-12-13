"""Score swizzle candidates: glyphs should sit INSIDE 16px cells.
score = interior ink fraction - border-line ink fraction. Render top 12."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_87b8869d8d'))
src = open(_ptp_config.value('input_27e0ffcb1a'), encoding='utf-8').read()
cut = src.index('# render strip')
exec(compile(src[:cut], 'swiz_visual_core', 'exec'))
import numpy as np
from PIL import Image, ImageDraw

def score_page(page):
    a = page[:, :, 3] > 64
    border = np.zeros_like(a)
    for k in range(0, 256, 16):
        border[k, :] = True
        border[:, k] = True
    bi = a[border].mean() if border.any() else 0
    ii = a[~border].mean()
    occ = 0
    for cy in range(16):
        for cx in range(16):
            cell = a[cy * 16:cy * 16 + 16, cx * 16:cx * 16 + 16]
            if cell.mean() > 0.05:
                occ += 1
    return (ii - bi, ii, bi, occ)
res = []
for name, (pl, _) in cands.items():
    page = render_place(pl)
    s, ii, bi, occ = score_page(page)
    res.append((s, ii, bi, occ, name, pl))
res.sort(reverse=True)
print('%-22s %8s %8s %8s %6s' % ('name', 'score', 'interior', 'border', 'occup'))
for s, ii, bi, occ, name, pl in res[:20]:
    print('%-22s %8.4f %8.4f %8.4f %6d' % (name, s, ii, bi, occ))
print('...')
for s, ii, bi, occ, name, pl in res[-5:]:
    print('%-22s %8.4f %8.4f %8.4f %6d' % (name, s, ii, bi, occ))
top = res[:12]
SCALE = 1
img = Image.new('L', (256 + 100, (256 + 16) * len(top) + 10), 40)
dr = ImageDraw.Draw(img)
for i, (s, ii, bi, occ, name, pl) in enumerate(top):
    page = render_place(pl)
    im = Image.fromarray(page[:, :, 3], 'L')
    y = 5 + i * (256 + 16)
    img.paste(im, (95, y))
    dr.text((2, y + 120), '%2d %s' % (i, name[:13]), fill=255)
img.save(_ptp_config.value('input_2dd231d9b3'))
print('wrote swiz_top12.png', img.size)
