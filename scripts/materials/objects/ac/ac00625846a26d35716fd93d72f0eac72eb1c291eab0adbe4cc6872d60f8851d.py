"""把指定格子渲染成带标号的字形卡片（每格独立方框），便于精确辨认。
用法: python cards.py row c0 c1 [scale]
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_51ddc73f01')
d = open(W + 'ar999_0000.bin', 'rb').read()
e = struct.unpack_from('<I', d, 4)[0]
ents = []
o = 8
for i in range(e):
    ents.append((struct.unpack_from('<I', d, o)[0], struct.unpack_from('<I', d, o + 4)[0]))
    o += 8
off, end = ents[0]
e0 = d[off:end]
px = np.frombuffer(e0[64:64 + 512 * 872], dtype=np.uint8)
Wd, Hd = (512, 872)
i = np.arange(Wd * Hd)
y = i // Wd
x = i % Wd
rb = Wd // 32
bb = 32 * 8
o2 = (y // 8 * rb + x // 32) * bb + y % 8 * 32 + x % 32
img = px[o2].reshape(Hd, Wd) >= 80
A = np.where(img, 0, 255).astype(np.uint8)
row = int(sys.argv[1])
c0 = int(sys.argv[2])
c1 = int(sys.argv[3])
S = int(sys.argv[4]) if len(sys.argv) > 4 else 14
n = c1 - c0 + 1
COLS = 8
rows = (n + COLS - 1) // COLS
BOX = 8 * S + 30
im = Image.new('RGB', (COLS * BOX, rows * BOX), (255, 255, 255))
dr = ImageDraw.Draw(im)
try:
    f = ImageFont.truetype(_ptp_config.value('input_fcac34b1ba'), 18)
except Exception:
    f = None
for k in range(n):
    c = c0 + k
    g = A[row * 8:row * 8 + 8, c * 8:c * 8 + 8]
    ys, xs = np.where(g < 128)
    g2 = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1] if len(ys) else g
    hh, ww = g2.shape
    sc = min((BOX - 34) / max(ww, 1), (BOX - 34) / max(hh, 1))
    gi = Image.fromarray(g2, 'L').resize((max(1, int(ww * sc)), max(1, int(hh * sc))), Image.NEAREST)
    bx = k % COLS * BOX
    by = k // COLS * BOX
    dr.rectangle([bx, by, bx + BOX - 1, by + BOX - 1], outline=(190, 190, 255))
    im.paste(gi, (bx + (BOX - gi.size[0]) // 2, by + 26 + (BOX - 26 - gi.size[1]) // 2))
    if f:
        dr.text((bx + 4, by + 3), 'r%dc%d i=%d' % (row, c, row * 64 + c - 132), fill=(180, 0, 0), font=f)
fn = 'cards_r%d_c%d-%d.png' % (row, c0, c1)
im.save(W + fn)
print('saved', fn, im.size)
