"""并排对照（自动配对渲染）：上排=图集 cell，下排=字体 8px 渲染候选字。
用法: python sbs.py c0 chars...   （chars 逐个对应 c0,c0+1,...）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W = _ptp_config.value('input_2d8a347b27')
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
chars = sys.argv[2:]
n = len(chars)
PER = 10
S = 14
BOX = 8 * S + 20
rows = (n + PER - 1) // PER
im = Image.new('RGB', (PER * BOX, rows * (2 * BOX + 12)), (255, 255, 255))
dr = ImageDraw.Draw(im)
lb = ImageFont.truetype(_ptp_config.value('input_2f5f5a205a'), 14)
ft = ImageFont.truetype(_ptp_config.value('input_211cb5b06d'), 8)
for k, ch in enumerate(chars):
    c = c0 + k
    r, cc = (c // 64, c % 64)
    g = IDX[r * 8:r * 8 + 8, cc * 8:cc * 8 + 8].astype(float)
    gray = 255 - g / max(g.max(), 1) * 255
    gi = Image.fromarray(gray.astype(np.uint8), 'L').resize((8 * S, 8 * S), Image.NEAREST)
    bx = k % PER * BOX + 12
    by = k // PER * (2 * BOX + 12) + 18
    dr.rectangle([bx - 12, by - 18, bx + 8 * S + 8, by + 8 * S + 8], outline=(200, 200, 255))
    dr.text((bx - 10, by - 16), 'c%d' % c, fill=(200, 0, 0), font=lb)
    im.paste(gi, (bx, by))
    im8 = Image.new('L', (10, 10), 255)
    ImageDraw.Draw(im8).text((1, 0), ch, fill=0, font=ft)
    a8 = np.asarray(im8)[:8, :8]
    ri = Image.fromarray(a8, 'L').resize((8 * S, 8 * S), Image.NEAREST)
    ry = by + 8 * S + 22
    dr.rectangle([bx - 12, ry - 18, bx + 8 * S + 8, ry + 8 * S + 8], outline=(200, 255, 200))
    dr.text((bx - 10, ry - 16), ch, fill=(0, 120, 0), font=lb)
    im.paste(ri, (bx, ry))
fn = 'sbs_%d.png' % c0
im.save(W + fn)
print('saved', fn, im.size)
