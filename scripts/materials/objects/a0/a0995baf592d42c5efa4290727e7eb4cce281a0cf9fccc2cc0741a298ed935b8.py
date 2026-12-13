"""对照条：上=图集字形(码下标 i0..)，下=系统字体渲染的候选字(8px)。
用法: python cmp2.py i0 fontfile char1 char2 ...
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_134323166f')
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
i0 = int(sys.argv[1])
fontfile = sys.argv[2]
chars = sys.argv[3:]
n = len(chars)
S = 14
CW = 8 * S + 20
im = Image.new('RGB', (n * CW, 2 * (8 * S + 26) + 10), (255, 255, 255))
dr = ImageDraw.Draw(im)
lb = ImageFont.truetype(_ptp_config.value('input_072b9d1af6'), 14)
ft = ImageFont.truetype(fontfile, 8)
for k in range(n):
    c = i0 + k + 132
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
    bx = k * CW
    im.paste(gi, (bx + 10, 20))
    dr.text((bx + 2, 2), 'i=%d' % (i0 + k), fill=(180, 0, 0), font=lb)
    dr.rectangle([bx, 0, bx + CW - 1, 8 * S + 24], outline=(200, 200, 255))
    im8 = Image.new('L', (8, 8), 255)
    ImageDraw.Draw(im8).text((0, 0), chars[k], fill=0, font=ft)
    ri = im8.resize((8 * S, 8 * S), Image.NEAREST)
    by = 8 * S + 30
    im.paste(ri, (bx + 10, by + 18))
    dr.text((bx + 2, by), chars[k], fill=(0, 100, 0), font=lb)
    dr.rectangle([bx, by - 2, bx + CW - 1, by + 8 * S + 20], outline=(200, 255, 200))
fn = 'cmp2_i%d.png' % i0
im.save(W + fn)
print('saved', fn, im.size, 'font=', os.path.basename(fontfile))
