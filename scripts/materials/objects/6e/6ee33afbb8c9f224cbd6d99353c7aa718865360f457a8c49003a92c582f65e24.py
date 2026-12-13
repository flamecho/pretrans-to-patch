"""Render specific gi cells at large scale."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, numpy as np
sys.path.insert(0, _ptp_config.value('input_c4556d23ab'))
from PIL import Image, ImageDraw
from font import glyph_img, CELL
import emit_v3 as E
gis = [int(x) for x in sys.argv[1].split(',')]
SC = int(sys.argv[2]) if len(sys.argv) > 2 else 12
COLS = int(sys.argv[3]) if len(sys.argv) > 3 else 6
out = sys.argv[4] if len(sys.argv) > 4 else 'big_slots.png'
rows = (len(gis) + COLS - 1) // COLS
cw = CELL * SC
chh = CELL * SC + 22
img = Image.new('L', (COLS * cw, rows * chh), 0)
dr = ImageDraw.Draw(img)
for k, gi in enumerate(gis):
    r = k // COLS
    c = k % COLS
    g = glyph_img(gi)
    if g.size:
        big = np.kron(g, np.ones((SC, SC), np.uint8))
        img.paste(Image.fromarray(big, 'L'), (c * cw, r * chh))
    dr.text((c * cw + 2, r * chh + CELL * SC + 4), '%d %s' % (gi, E.GP.get(gi, '.')), fill=255)
img.save(out)
print('saved', out, img.size)
