"""按「码下标 i」区间渲染字形卡片（cell = i + 132），用调色板灰度渲染。
用法: python cards2.py i0 i1 [scale] [cols]
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_9a27ac6685')
d = open(W + 'ar999_0000.bin', 'rb').read()
e = struct.unpack_from('<I', d, 4)[0]
ents = []
o = 8
for i in range(e):
    ents.append((struct.unpack_from('<I', d, o)[0], struct.unpack_from('<I', d, o + 4)[0]))
    o += 8
off, end = ents[0]
e0 = d[off:end]
pal = e0[:64]
px = np.frombuffer(e0[64:64 + 512 * 872], dtype=np.uint8)
Wd, Hd = (512, 872)
i = np.arange(Wd * Hd)
y = i // Wd
x = i % Wd
rb = Wd // 32
bb = 32 * 8
o2 = (y // 8 * rb + x // 32) * bb + y % 8 * 32 + x % 32
IDX = px[o2].reshape(Hd, Wd)
print('palette:', [tuple(pal[j * 4:j * 4 + 4]) for j in range(16)][:8])

def cell_img(i):
    c = i + 132
    if c < 0 or c >= 64 * 109:
        return None
    r, cc = (c // 64, c % 64)
    return (IDX[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8], r, cc)
i0, i1 = (int(sys.argv[1]), int(sys.argv[2]))
S = int(sys.argv[3]) if len(sys.argv) > 3 else 14
COLS = int(sys.argv[4]) if len(sys.argv) > 4 else 8
n = i1 - i0 + 1
rows = (n + COLS - 1) // COLS
BOX = 8 * S + 34
im = Image.new('RGB', (COLS * BOX, rows * BOX), (255, 255, 255))
dr = ImageDraw.Draw(im)
try:
    f = ImageFont.truetype(_ptp_config.value('input_17ed29789a'), 18)
except Exception:
    f = None
for k in range(n):
    g, r, cc = cell_img(i0 + k)
    ink = g > 0
    ys, xs = np.where(ink)
    if len(ys):
        g2 = g[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(float)
        m = g2.max()
        gray = 255 - g2 / max(m, 1) * 255
        gi = Image.fromarray(gray.astype(np.uint8), 'L')
    else:
        gi = Image.new('L', (8, 8), 255)
    hh, ww = gi.size
    sc = min((BOX - 38) / max(ww, 1), (BOX - 38) / max(hh, 1))
    gi = gi.resize((max(1, int(ww * sc)), max(1, int(hh * sc))), Image.NEAREST)
    bx = k % COLS * BOX
    by = k // COLS * BOX
    dr.rectangle([bx, by, bx + BOX - 1, by + BOX - 1], outline=(190, 190, 255))
    im.paste(gi, (bx + (BOX - gi.size[0]) // 2, by + 30 + (BOX - 30 - gi.size[1]) // 2))
    if f:
        dr.text((bx + 4, by + 4), 'i%d' % (i0 + k), fill=(180, 0, 0), font=f)
        dr.text((bx + 4, by + 4 + 18 * 0), '', fill=(0, 0, 0), font=f)
fn = 'cells_i%d-%d_s%d.png' % (i0, i1, S)
im.save(W + fn)
print('saved', fn, im.size)
