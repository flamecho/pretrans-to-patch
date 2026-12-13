"""Render the font-atlas cells around the repurposed slots so we can read the real
glyph.  Prints the JIS position each SJIS pair maps to, then draws a labelled grid."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_93a2cabde6'))
import numpy as np
from PIL import Image, ImageDraw
from font import glyph_img, CELL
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
            b = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
pairs = sys.argv[1:] or ['8190', '8191', '8192']
gis = []
for h in pairs:
    b = bytes.fromhex(h)
    try:
        ch = b.decode('cp932')
    except Exception:
        ch = '?'
    jp = None
    for k, v in pos.items():
        if v == ch:
            jp = k
            break
    print('%s -> cp932 %r  jispos=%s  gi=%s' % (h, ch, jp, jp + 1 if jp is not None else None))
    if jp is not None:
        gis.append(jp + 1)
lo = min(gis) - 6
hi = max(gis) + 7
gis = list(range(lo, hi))
cols = 12
sc = 6
rows = (len(gis) + cols - 1) // cols
W = cols * CELL * sc
H = rows * (CELL * sc + 14)
img = Image.new('L', (W, H), 0)
dr = ImageDraw.Draw(img)
for k, g in enumerate(gis):
    r = k // cols
    c = k % cols
    a = glyph_img(g)
    if a.size == 0:
        continue
    big = np.kron(a, np.ones((sc, sc), np.uint8))
    img.paste(Image.fromarray(big, 'L'), (c * CELL * sc, r * (CELL * sc + 14)))
    dr.text((c * CELL * sc, r * (CELL * sc + 14) + CELL * sc + 2), str(g), fill=255)
img.save('slots_glyph.png')
print('saved slots_glyph.png', img.size, 'cells', gis[0], '..', gis[-1])
