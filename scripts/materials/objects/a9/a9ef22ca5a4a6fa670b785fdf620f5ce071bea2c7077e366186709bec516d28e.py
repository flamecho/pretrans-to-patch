"""Render a labeled grid of glyphs for a gi range, BIG. Usage: render_big.py <gi0> <gi1> <out.png> [cols]"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, _ptp_config.value('input_2dfcf39a98'))
from font import glyph_img
gi0 = int(sys.argv[1])
gi1 = int(sys.argv[2])
out = sys.argv[3]
COLS = int(sys.argv[4]) if len(sys.argv) > 4 else 8
SCALE = 6
PAD = 4
LABEL_H = 16
CELL = 28
gis = list(range(gi0, gi1 + 1))
ROWS = (len(gis) + COLS - 1) // COLS
cw = CELL * SCALE + PAD
ch = CELL * SCALE + PAD + LABEL_H
W = COLS * cw + PAD
H = ROWS * ch + PAD
img = Image.new('RGB', (W, H), (0, 0, 0))
px = img.load()
for k, gi in enumerate(gis):
    r = k // COLS
    c = k % COLS
    g = glyph_img(gi)
    y0 = PAD + r * ch
    x0 = PAD + c * cw
    big = np.kron(g, np.ones((SCALE, SCALE), np.uint8))
    for yy in range(CELL * SCALE):
        for xx in range(CELL * SCALE):
            v = int(big[yy, xx])
            px[x0 + xx, y0 + yy] = (v, v, v)
dr = ImageDraw.Draw(img)
for k, gi in enumerate(gis):
    r = k // COLS
    c = k % COLS
    x0 = PAD + c * cw
    y0 = PAD + r * ch + CELL * SCALE + 2
    dr.text((x0 + 8, y0), str(gi), fill=(0, 255, 255))
img.save(out)
print('saved', out, img.size, 'range', gi0, gi1)
