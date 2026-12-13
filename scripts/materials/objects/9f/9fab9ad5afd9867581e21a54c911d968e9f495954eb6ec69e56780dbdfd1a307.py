"""渲染 ar999 字体图集（高倍放大 + 行列标号）。
用法: python render3.py r0 r1 c0 c1 x
输出 atlas_R{r0}-{r1}_C{c0}-{c1}_x{X}.png
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_2f57235f2d')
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
a = np.where(img, 0, 255).astype(np.uint8)
r0, r1, c0, c1 = (int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
S = int(sys.argv[5]) if len(sys.argv) > 5 else 14
CELL = 8
sub = a[r0 * CELL:r1 * CELL, c0 * CELL:c1 * CELL]
h, w = sub.shape
im = Image.fromarray(sub, 'L').resize((w * S, h * S), Image.NEAREST).convert('RGB')
dr = ImageDraw.Draw(im)
try:
    fnt2 = ImageFont.truetype(_ptp_config.value('input_5f464c672f'), 22)
except Exception:
    fnt2 = None
CS = CELL * S
for c in range(c0, c1 + 1):
    xx = (c - c0) * CS
    dr.line([(xx, 0), (xx, h * S)], fill=(170, 200, 255), width=1)
    if fnt2 and c < c1:
        dr.text(((c - c0) * CS + 3, 2), str(c), fill=(0, 0, 210), font=fnt2)
for r in range(r0, r1 + 1):
    yy = (r - r0) * CS
    dr.line([(0, yy), (w * S, yy)], fill=(255, 150, 150), width=3)
    if fnt2 and r < r1:
        dr.text((3, (r - r0) * CS + 3), 'r%d' % r, fill=(210, 0, 0), font=fnt2)
fn = 'atlas_R%d-%d_C%d-%d_x%d.png' % (r0, r1, c0, c1, S)
im.save(W + fn)
print('saved', fn, im.size)
