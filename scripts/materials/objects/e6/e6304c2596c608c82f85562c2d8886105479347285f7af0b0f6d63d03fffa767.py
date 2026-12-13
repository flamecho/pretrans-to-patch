"""Render atlas cells for a gi range with labels (gi + JIS char), to inspect glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, _ptp_config.value('input_421f4616c5'))
from font import glyph_img, CELL
a = int(sys.argv[1])
b = int(sys.argv[2])
out = sys.argv[3]
SC = int(sys.argv[4]) if len(sys.argv) > 4 else 5
COLS = int(sys.argv[5]) if len(sys.argv) > 5 else 10
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1:
            continue
        try:
            bb = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = bb.find(b'\x1b$B')
        if i < 0:
            continue
        body = bb[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {p + 1: c for p, c in pos.items()}
gis = list(range(a, b + 1))
rows = (len(gis) + COLS - 1) // COLS
cw = CELL * SC
chh = CELL * SC + 14
W = COLS * cw
H = rows * chh
img = Image.new('L', (W, H), 0)
dr = ImageDraw.Draw(img)
for k, gi in enumerate(gis):
    r = k // COLS
    c = k % COLS
    g = glyph_img(gi)
    if g.size:
        big = np.kron(g, np.ones((SC, SC), np.uint8))
        img.paste(Image.fromarray(big, 'L'), (c * cw, r * chh))
    lab = '%d %s' % (gi, GP.get(gi, '.'))
    dr.text((c * cw + 1, r * chh + CELL * SC + 1), lab, fill=255)
img.save(out)
print('saved', out, img.size, 'gis', a, b)
