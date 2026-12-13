raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, collections, json
w = Path(_ptp_config.value('input_d23415f326'))
sys.path[:0] = [str(w), _ptp_config.value('input_e2f2a197b0')]
from garnet_font import Font, bake, palette_from_pair
from PIL import Image, ImageDraw, ImageFont
f = Font((w / 'font_original.uf').read_bytes())
old = Font((w / 'font_samples/B_SourceHanSerifSC_Medium_16px.uf').read_bytes())
d = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(d[1062088:1062096])
path = Path(_ptp_config.value('input_3f7ff825a1'))
text = '世界時間主名前私心愛'
rows = [('Original', f), ('Previous B', old)]
for level in [0.7, 0.55, 0.45]:
    rep = {}
    for c in text:
        width, height, _, _ = f.record(f.index(c))
        rep[c] = bake(c, path, width, height, pal, core_saturation=level, fill_gamma=0.85, minimum_fill_index=9)
    font = Font(f.replace_sample(rep))
    rows.append((f'B2 white saturation {level}', font))
im = Image.new('RGB', (1100, 750), '#46505b')
dr = ImageDraw.Draw(im)
ui = ImageFont.truetype(_ptp_config.value('input_d38038207c'), 20)
for i, (label, font) in enumerate(rows):
    dr.text((20, i * 145 + 8), label, font=ui, fill='white')
    h = collections.Counter((k for c in text for row in font.indices(c) for k in row))
    print(label, dict(sorted(h.items())), 'white%', round(h[15] / sum((v for k, v in h.items() if k >= 5)) * 100, 1))
    line = Image.new('RGBA', (220, 25))
    for n, c in enumerate(text):
        line.alpha_composite(font.image(c, pal), (n * 22, 0))
    large = line.resize((880, 100), Image.Resampling.NEAREST)
    im.paste(large, (20, i * 145 + 35), large)
im.save(w / 'brightness_probe_v2.png')
