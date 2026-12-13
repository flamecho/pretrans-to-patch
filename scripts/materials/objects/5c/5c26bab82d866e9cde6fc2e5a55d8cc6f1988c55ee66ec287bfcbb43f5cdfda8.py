"""渲染 ar999 字体图集：黑字白底 + 坐标网格，便于人工辨认字形顺序。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_e0f9a93c83')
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
S = 2
im = Image.fromarray(a, 'L').resize((Wd * S, Hd * S), Image.NEAREST).convert('RGB')
dr = ImageDraw.Draw(im)
try:
    fnt = ImageFont.truetype(_ptp_config.value('input_2ca0d5b32c'), 14)
except Exception:
    fnt = None
CELL = 8 * S
for c in range(0, 65):
    xx = c * CELL
    dr.line([(xx, 0), (xx, Hd * S)], fill=(200, 200, 255), width=1)
for r in range(0, 110):
    yy = r * CELL
    dr.line([(0, yy), (Wd * S, yy)], fill=(255, 200, 200), width=1)
im.save(W + 'atlas_full_x2.png')
print('saved atlas_full_x2.png', im.size)
S2 = 4
top = a[:8 * 8, :]
im2 = Image.fromarray(top, 'L').resize((Wd * S2, 8 * 8 * S2), Image.NEAREST).convert('RGB')
dr2 = ImageDraw.Draw(im2)
CELL2 = 8 * S2
for c in range(0, 65):
    dr2.line([(c * CELL2, 0), (c * CELL2, 8 * 8 * S2)], fill=(180, 180, 255), width=1)
    if c % 8 == 0 and fnt:
        dr2.text((c * CELL2 + 2, 2), str(c), fill=(0, 0, 200), font=fnt)
for r in range(0, 9):
    dr2.line([(0, r * CELL2), (Wd * S2, r * CELL2)], fill=(255, 180, 180), width=1)
    if fnt:
        dr2.text((2, r * CELL2 + 2), 'r%d' % r, fill=(200, 0, 0), font=fnt)
im2.save(W + 'atlas_top8_x4.png')
print('saved atlas_top8_x4.png', im2.size)
