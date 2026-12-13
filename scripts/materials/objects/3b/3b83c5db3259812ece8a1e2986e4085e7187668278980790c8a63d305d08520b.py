"""网格大图：把 cell 区间按 cols 列排布，每格带标号。用法: python grid2.py c0 c1 [cols] [scale]"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_403651eea4')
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
IDX = px[o2].reshape(Hd, Wd)
c0 = int(sys.argv[1])
c1 = int(sys.argv[2])
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 12
S = int(sys.argv[4]) if len(sys.argv) > 4 else 12
n = c1 - c0 + 1
rows = (n + cols - 1) // cols
BOX = 8 * S + 24
im = Image.new('RGB', (cols * BOX, rows * BOX), (255, 255, 255))
dr = ImageDraw.Draw(im)
try:
    f = ImageFont.truetype(_ptp_config.value('input_4161106b1d'), 15)
except Exception:
    f = None
for k in range(n):
    c = c0 + k
    r, cc = (c // 64, c % 64)
    g = IDX[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8]
    ink = g > 0
    ys, xs = np.where(ink)
    if len(ys):
        g2 = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(float)
        gray = 255 - g2 / max(g2.max(), 1) * 255
        gi = Image.fromarray(gray.astype(np.uint8), 'L')
    else:
        gi = Image.new('L', (8, 8), 255)
    hh, ww = gi.size
    sc = min(8 * S / max(ww, 1), 8 * S / max(hh, 1))
    gi = gi.resize((max(1, int(ww * sc)), max(1, int(hh * sc))), Image.NEAREST)
    bx = k % cols * BOX
    by = k // cols * BOX
    im.paste(gi, (bx + (BOX - gi.size[0]) // 2, by + 20 + (8 * S - gi.size[1]) // 2))
    if f:
        dr.text((bx + 2, by + 2), '%d' % c, fill=(200, 0, 0), font=f)
    dr.rectangle([bx, by, bx + BOX - 1, by + BOX - 1], outline=(215, 215, 255))
fn = 'grid2_%d_%d.png' % (c0, c1)
im.save(W + fn)
print('saved', fn, im.size)
