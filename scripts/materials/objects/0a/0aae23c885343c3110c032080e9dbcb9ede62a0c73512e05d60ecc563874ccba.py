"""渲染 ar999 字体图集（高倍放大 + 行列标号），用于视觉辨认字形顺序。
用法: python render2.py r0 r1 [x]   -> 输出 atlas_R{r0}_{r1}_x{X}.png
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_ef327aa2a6')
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
r0 = int(sys.argv[1])
r1 = int(sys.argv[2])
S = int(sys.argv[3]) if len(sys.argv) > 3 else 12
CELL = 8
sub = a[r0 * CELL:r1 * CELL, :]
h = sub.shape[0]
im = Image.fromarray(sub, 'L').resize((Wd * S, h * S), Image.NEAREST).convert('RGB')
dr = ImageDraw.Draw(im)
try:
    fnt = ImageFont.truetype(_ptp_config.value('input_e20dd9cfe7'), 20)
    fnt2 = ImageFont.truetype(_ptp_config.value('input_e20dd9cfe7'), 16)
except Exception:
    fnt = fnt2 = None
CS = CELL * S
for c in range(0, 65):
    xx = c * CS
    dr.line([(xx, 0), (xx, h * S)], fill=(170, 200, 255), width=1)
    if fnt2 and c < 64:
        dr.text((c * CS + 2, 2), str(c), fill=(0, 0, 210), font=fnt2)
for r in range(r0, r1 + 1):
    yy = (r - r0) * CS
    dr.line([(0, yy), (Wd * S, yy)], fill=(255, 160, 160), width=2)
im.save(W + 'atlas_R%d_%d_x%d.png' % (r0, r1, S))
print('saved atlas_R%d_%d_x%d.png' % (r0, r1, S), im.size)
print('row %d: cells %d..%d -> code idx %d..%d' % (r0, r0 * 64, r0 * 64 + 63, r0 * 64 - 132, r0 * 64 + 63 - 132))
print('row %d: cells %d..%d -> code idx %d..%d' % (r1 - 1, (r1 - 1) * 64, (r1 - 1) * 64 + 63, (r1 - 1) * 64 - 132, (r1 - 1) * 64 + 63 - 132))
