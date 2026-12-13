"""Render atlas glyph at gi(code) for a given K, labeled by hex code."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, _ptp_config.value('input_7e577d9620'))
from font import glyph_img
K = int(sys.argv[1], 0)
c0 = int(sys.argv[2], 0)
c1 = int(sys.argv[3], 0)
out = sys.argv[4]
COLS = 16
SCALE = 4
PAD = 4
LABEL_H = 16
CELL = 28
codes = list(range(c0, c1 + 1))
ROWS = (len(codes) + COLS - 1) // COLS
cw = CELL * SCALE + PAD
ch = CELL * SCALE + PAD + LABEL_H
W = COLS * cw + PAD
H = ROWS * ch + PAD
img = Image.new('RGB', (W, H), (0, 0, 0))
px = img.load()
for k, code in enumerate(codes):
    r = k // COLS
    c = k % COLS
    gi = code + K
    g = glyph_img(gi) if 0 <= gi < 7424 else np.zeros((CELL, CELL), np.uint8)
    y0 = PAD + r * ch
    x0 = PAD + c * cw
    big = np.kron(g, np.ones((SCALE, SCALE), np.uint8))
    for yy in range(CELL * SCALE):
        for xx in range(CELL * SCALE):
            v = int(big[yy, xx])
            px[x0 + xx, y0 + yy] = (v, v, v)
dr = ImageDraw.Draw(img)
for k, code in enumerate(codes):
    r = k // COLS
    c = k % COLS
    x0 = PAD + c * cw
    y0 = PAD + r * ch + CELL * SCALE + 2
    dr.text((x0 + 6, y0), '%02x' % code, fill=(0, 255, 255))
img.save(out)
print('saved', out, img.size)
