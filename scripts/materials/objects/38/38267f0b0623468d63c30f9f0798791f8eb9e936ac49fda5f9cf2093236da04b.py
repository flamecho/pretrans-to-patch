raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import struct, sys
sys.path[:0] = [_ptp_config.value('input_e184a9a456')]
from PIL import Image, ImageDraw, ImageFont
w = Path(__file__).parent
d = (w / 'EBOOT.elf').read_bytes()
f = (w / 'font_original.uf').read_bytes()
print('colors')
for i in range(16):
    print(i, tuple(d[1062088 + i * 8:1062096 + i * 8]))
palbase = d[1062088:1062096]
fill = tuple(palbase[:3]) + (min(palbase[3] * 2, 255),)
stroke = tuple(palbase[4:7]) + (min(palbase[7] * 2, 255),)
pal = [(0, 0, 0, 0), stroke[:3] + (0,), stroke[:3] + (stroke[3] >> 2,), stroke, stroke] + [tuple(((fill[k] * j + stroke[k] * (11 - j)) // 11 for k in range(4))) for j in range(1, 12)]
print('palette', pal)
ranges, entry, pixels = struct.unpack_from('<3I', f, 20)
nr = struct.unpack_from('<H', f, 2)[0]

def glyph(c):
    key = int.from_bytes(c.encode('cp932'), 'big')
    idx = None
    for r in range(nr):
        a, b, g = struct.unpack_from('<3I', f, ranges + r * 12)
        if a <= key < b:
            idx = g + key - a
    if idx is None:
        raise ValueError(c)
    width, height, length, off = struct.unpack_from('<BBHI', f, entry + idx * 8)
    stride = length // height
    raw = f[pixels + off:pixels + off + length]
    im = Image.new('RGBA', (width, height))
    px = im.load()
    for y in range(height):
        for x in range(width):
            v = raw[y * stride + x // 2]
            val = v >> 4 if x % 2 == 0 else v & 15
            px[x, y] = pal[val]
    return im
sample = '世界時間主名前私心愛'
im = Image.new('RGB', (560, 220), (70, 80, 90))
draw = ImageDraw.Draw(im)
for i, c in enumerate(sample):
    g = glyph(c)
    im.paste(g.resize((36, 50), Image.Resampling.NEAREST), (15 + i * 50, 25), g.resize((36, 50), Image.Resampling.NEAREST))
    im.paste(g.resize((36, 50), Image.Resampling.NEAREST), (15 + i * 50, 110), g.resize((36, 50), Image.Resampling.NEAREST))
im.save(w / 'original_probe.png')
