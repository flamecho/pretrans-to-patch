"""Render labeled grid: white glyph on black + cyan index text under each cell."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, _ptp_config.value('input_0489c9aca8'))
from font import glyph_img, PER_PAGE, COLS, ROWS, CELL
SCALE = 3
PAD = 2
LABEL_H = 10

def render_page_labeled(t, path):
    cw = CELL * SCALE + PAD
    ch = CELL * SCALE + PAD + LABEL_H
    W = COLS * cw + PAD
    H = ROWS * ch + PAD
    img = Image.new('RGB', (W, H), (0, 0, 0))
    px = img.load()
    for r in range(ROWS):
        for c in range(COLS):
            gi = t * PER_PAGE + r * COLS + c
            g = glyph_img(gi)
            y0 = PAD + r * ch
            x0 = PAD + c * cw
            big = np.kron(g, np.ones((SCALE, SCALE), np.uint8))
            for yy in range(CELL * SCALE):
                for xx in range(CELL * SCALE):
                    v = int(big[yy, xx])
                    px[x0 + xx, y0 + yy] = (v, v, v)
    dr = ImageDraw.Draw(img)
    for r in range(ROWS):
        for c in range(COLS):
            gi = t * PER_PAGE + r * COLS + c
            x0 = PAD + c * cw
            y0 = PAD + r * ch + CELL * SCALE + 1
            dr.text((x0, y0), str(gi), fill=(0, 255, 255))
    img = img.resize((W * 1, H * 1), Image.NEAREST)
    img.save(path)
    print('saved', path, img.size)
if __name__ == '__main__':
    for t in (0, 1, 2, 3):
        render_page_labeled(t, 'L%d.png' % t)
