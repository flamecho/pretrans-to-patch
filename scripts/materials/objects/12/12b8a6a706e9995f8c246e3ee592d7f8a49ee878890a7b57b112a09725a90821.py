"""Render atlas cells for suspicious chars — gi taken from the authoritative GP map."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle, numpy as np
sys.path.insert(0, _ptp_config.value('input_9dde70c381'))
from PIL import Image, ImageDraw
import emit_v3 as E
from font import glyph_img, CELL
msgs = pickle.load(open(E.SRC, 'rb'))
GP = E.GP
ch2gi = {}
for gi, ch in GP.items():
    ch2gi.setdefault(ch, gi)

def is_jp(ch):
    o = ord(ch)
    return 12352 <= o <= 12543 or 19968 <= o <= 40959 or ch in 'ー～'
susp = {}
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x) and m + 1 < n:
            try:
                ch = b[m:m + 2].decode('cp932')
            except Exception:
                m += 1
                continue
            if not is_jp(ch):
                susp.setdefault(ch, (x, b[m + 1]))
            m += 2
            continue
        m += 1
items = []
for ch, (hi, lo) in susp.items():
    gi = ch2gi.get(ch)
    items.append((gi, ch, '%02x%02x' % (hi, lo)))
items = [t for t in items if t[0]]
items.sort()
print('suspicious chars:', len(items))
for gi, ch, h in items:
    print('  gi=%-5d %r  %s' % (gi, ch, h))
SC = 8
COLS = 8
sel = items
rows = (len(sel) + COLS - 1) // COLS
cw = CELL * SC
chh = CELL * SC + 18
img = Image.new('L', (COLS * cw, rows * chh), 0)
dr = ImageDraw.Draw(img)
for k, (gi, ch, h) in enumerate(sel):
    r = k // COLS
    c = k % COLS
    g = glyph_img(gi)
    if g.size:
        big = np.kron(g, np.ones((SC, SC), np.uint8))
        img.paste(Image.fromarray(big, 'L'), (c * cw, r * chh))
    dr.text((c * cw + 1, r * chh + CELL * SC + 3), '%d %s' % (gi, h), fill=255)
img.save('repl_slots.png')
print('saved repl_slots.png', img.size, 'rows', rows)
