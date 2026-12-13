raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, collections, json
w = Path(_ptp_config.value('input_2d27f709d6'))
sys.path[:0] = [str(w), _ptp_config.value('input_2f29b40844')]
from garnet_font import Font, palette_from_pair
from PIL import Image, ImageDraw, ImageFont
f = Font((w / 'font_samples_v3/B3_Medium_outline_1p50_32x.uf').read_bytes())
elf = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(elf[1062088:1062096])
chars = '世界時間主名前私心愛'
im = Image.new('RGB', (1260, 900), 'white')
dr = ImageDraw.Draw(im)
ui = ImageFont.truetype(_ptp_config.value('input_cf48b78b4a'), 20)
for n, c in enumerate(chars):
    a = f.indices(c)
    h = len(a)
    width = len(a[0])
    pts = []

    def v(x, y):
        return a[y][x] if 0 <= y < h and 0 <= x < width else 0
    for y in range(h):
        for x in range(width):
            if a[y][x] not in (3, 4):
                continue
            ortho = sum((pal[v(x + dx, y + dy)][3] >= 128 for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]))
            alln = sum((pal[v(x + dx, y + dy)][3] >= 128 for dy in [-1, 0, 1] for dx in [-1, 0, 1] if dx or dy))
            if ortho <= 1 or alln <= 3:
                pts.append((x, y, ortho, alln))
    print(c, pts)
    left = 15 + n % 5 * 250
    top = 15 + n // 5 * 440
    dr.text((left, top), c + ' 突点候选', font=ui, fill='black')
    g = f.image(c, pal).resize((width * 12, h * 12), Image.Resampling.NEAREST)
    im.paste(g, (left, top + 35), g)
    for x, y, o, a8 in pts:
        dr.rectangle((left + x * 12, top + 35 + y * 12, left + x * 12 + 11, top + 35 + y * 12 + 11), outline='red', width=1)
im.save(w / 'outline_spurs_diagnostic.png')
