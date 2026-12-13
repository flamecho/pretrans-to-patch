"""Render labeled grid of glyph cells for a set of glyph indices."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, _ptp_config.value('input_62622e9a43'))
from font import glyph_img, PER_PAGE, COLS, ROWS, CELL
SCALE = 3
PAD = 2

def render_page_labeled(t, path):
    W = COLS * (CELL * SCALE + PAD) + PAD
    H = ROWS * (CELL * SCALE + PAD) + PAD
    img = Image.new('L', (W, H), 0)
    px = img.load()
    for r in range(ROWS):
        for c in range(COLS):
            gi = t * PER_PAGE + r * COLS + c
            g = glyph_img(gi)
            y0 = PAD + r * (CELL * SCALE + PAD)
            x0 = PAD + c * (CELL * SCALE + PAD)
            big = np.kron(g, np.ones((SCALE, SCALE), np.uint8))
            for yy in range(CELL * SCALE):
                for xx in range(CELL * SCALE):
                    px[x0 + xx, y0 + yy] = int(big[yy, xx])
    img.save(path)
    print('saved', path, img.size)
if __name__ == '__main__':
    t = int(sys.argv[1])
    out = sys.argv[2]
    render_page_labeled(t, out)
