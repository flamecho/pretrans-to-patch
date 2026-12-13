"""并排对照：图集字形 vs 用系统日文字体渲染的候选字。
用法: python compare.py i0 char1 char2 ...    (i0 = 起始码下标, cell=i+132)
输出 cmp_i{i0}.png
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_412656e15f')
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
FONTS = ['msgothic.ttc', 'msmincho.ttc', 'meiryo.ttc', 'YuGothM.ttc', 'yumin.ttf']
fpaths = []
import os
for f in FONTS:
    p = _ptp_config.value('input_7b85081a06') + f
    if os.path.exists(p):
        fpaths.append(p)
print('fonts:', fpaths)
i0 = int(sys.argv[1])
chars = sys.argv[2:]
GS = 16
RS = 16
CELLW = 8 * max(GS, RS) + 24
ROWH = CELLW + 22
n = len(chars)
COLS = 6
rows = (n + COLS - 1) // COLS
im = Image.new('RGB', (COLS * CELLW, 2 * ROWH + 2 * rows * ROWH), (255, 255, 255))
dr = ImageDraw.Draw(im)
f = ImageFont.truetype(_ptp_config.value('input_4c45b0a976'), 16)
fsmall = ImageFont.truetype(_ptp_config.value('input_4c45b0a976'), 15)

def ref_bitmap(ch, fp):
    try:
        ft = ImageFont.truetype(fp, 8)
    except Exception:
        return None
    im8 = Image.new('L', (8, 8), 255)
    dd = ImageDraw.Draw(im8)
    dd.text((0, 0), ch, fill=0, font=ft)
    a = np.array(im8)
    return a
ybase = 0
for bank, fp in enumerate(fpaths[:2] + [None]):
    if bank >= 2:
        break
    for k, ch in enumerate(chars):
        bx = k % COLS * CELLW
        by = bank * (rows * ROWH + 4) + k // COLS * ROWH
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
        sc = min(8 * GS / max(ww, 1), 8 * GS / max(hh, 1))
        gi = gi.resize((max(1, int(ww * sc)), max(1, int(hh * sc))), Image.NEAREST)
        im.paste(gi, (bx + 12 + (8 * GS - gi.size[0]) // 2, by + 22 + (8 * GS - gi.size[1]) // 2))
        dr.text((bx + 4, by + 2), 'i%d %s' % (i0 + k, ch), fill=(180, 0, 0), font=fsmall)
        dr.rectangle([bx, by, bx + CELLW - 1, by + ROWH - 1], outline=(210, 210, 255))
    for k, ch in enumerate(chars):
        bx = k % COLS * CELLW
        by = bank * (rows * ROWH + 4) + k // COLS * ROWH + 0
        rb8 = ref_bitmap(ch, fp)
        if rb8 is None:
            continue
        gi = Image.fromarray(rb8, 'L').resize((8 * RS, 8 * RS), Image.NEAREST)
        im.paste(gi, (bx + 12, by + 22))
fn = 'cmp_i%d.png' % i0
im.save(W + fn)
print('saved', fn, im.size)
