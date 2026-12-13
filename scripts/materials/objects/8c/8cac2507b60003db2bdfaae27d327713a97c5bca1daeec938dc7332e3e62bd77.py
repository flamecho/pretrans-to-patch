raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, collections
w = Path(_ptp_config.value('input_6c7a30a7c8'))
sys.path[:0] = [str(w), _ptp_config.value('input_aec6d2cb42')]
from garnet_font import Font, palette_from_pair
from PIL import Image, ImageDraw, ImageFont
original = Font((w / 'font_original.uf').read_bytes())
old = Font((w / 'font_samples_v3/B3_Medium_outline_1p50_32x.uf').read_bytes())
e = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(e[1062088:1062096])
text = '世界時間主名前私心愛'
rows = [('Original', original), ('Previous B3', old)]
for policy in ['axis_leaf', 'outer_corner']:
    rep = {}
    count = 0
    for c in text:
        a = old.indices(c)
        height = len(a)
        width = len(a[0])
        new = [r[:] for r in a]
        points = []

        def alpha(x, y):
            return pal[a[y][x]][3] if 0 <= x < width and 0 <= y < height else 0
        for y in range(height):
            for x in range(width):
                if a[y][x] not in (3, 4):
                    continue
                orth = sum((alpha(x + dx, y + dy) >= 128 for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]))
                near = sum((alpha(x + dx, y + dy) >= 128 for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy))
                if orth <= 1 if policy == 'axis_leaf' else near <= 3:
                    new[y][x] = 2
                    points.append((x, y))
        count += len(points)
        stride = (width + 7) // 8 * 4
        raw = bytearray(stride * height)
        for y in range(height):
            for x in range(width):
                raw[y * stride + x // 2] |= new[y][x] << (4 if x % 2 == 0 else 0)
        rep[c] = bytes(raw)
    f = Font(old.replace_sample(rep))
    rows.append((f'{policy}: {count} softened black endpoints', f))
im = Image.new('RGB', (1140, len(rows) * 185), 'white')
dr = ImageDraw.Draw(im)
ui = ImageFont.truetype(_ptp_config.value('input_07f1d65573'), 20)
for n, (label, f) in enumerate(rows):
    y = n * 185
    dr.text((15, y + 5), label, font=ui, fill='black')
    line = Image.new('RGBA', (220, 25))
    for i, c in enumerate(text):
        line.alpha_composite(f.image(c, pal), (i * 22, 0))
    z = line.resize((880, 100), Image.Resampling.NEAREST)
    im.paste(z, (15, y + 35), z)
    im.paste(line, (15, y + 145), line)
im.save(w / 'B4_terminal_softening_probe.png')
print([r[0] for r in rows])
