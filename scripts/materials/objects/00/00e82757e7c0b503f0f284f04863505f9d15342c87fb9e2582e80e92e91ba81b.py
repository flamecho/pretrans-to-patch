"""上下对照 ASCII：上=图集 cell 点阵，下=字体渲染候选字点阵（同尺度）。
用法: python art4.py c0 c1 [per] -- ch1 ch2 ...
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageFont, ImageDraw
W = _ptp_config.value('input_1f70336cd0')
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
per = int(sys.argv[3]) if len(sys.argv) > 3 else 8
chars = sys.argv[4:]
fonts = [_ptp_config.value('input_12a71c21f5')]
ft = ImageFont.truetype(fonts[0], 8)

def cell_ascii(c):
    r, cc = (c // 64, c % 64)
    g = IDX[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8]
    return [''.join(('#' if v >= 6 else '+' if v >= 2 else '.' for v in g[yy])) for yy in range(8)]

def ref_ascii(ch):
    im = Image.new('L', (8, 8), 255)
    ImageDraw.Draw(im).text((0, 0), ch, fill=0, font=ft)
    a = np.asarray(im)
    return [''.join(('#' if v <= 60 else '+' if v <= 180 else '.' for v in a[yy])) for yy in range(8)]
for start in range(c0, c1 + 1, per):
    group = list(range(start, min(start + per, c1 + 1)))
    print('ATLAS: ' + ''.join((('c%-3d' % c).ljust(10) for c in group)))
    A = [cell_ascii(c) for c in group]
    for yy in range(8):
        print('       ' + ''.join((A[k][yy] + '  ' for k in range(len(group)))))
    if chars:
        chs = chars[start - c0:start - c0 + len(group)]
        print('REF  : ' + ''.join(((ch if ch else '?').ljust(10) for ch in chs)))
        Rr = [ref_ascii(ch) if ch else ['........'] * 8 for ch in chs]
        for yy in range(8):
            print('       ' + ''.join((Rr[k][yy] + '  ' for k in range(len(group)))))
    print()
