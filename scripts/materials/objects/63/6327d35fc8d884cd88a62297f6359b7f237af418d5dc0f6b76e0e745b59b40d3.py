raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, collections, json
w = Path(_ptp_config.value('input_7dbfe4af1e'))
sys.path[:0] = [str(w), _ptp_config.value('input_b89c780d30')]
from garnet_font import Font, bake, palette_from_pair
from PIL import Image, ImageDraw, ImageFont
orig = Font((w / 'font_original.uf').read_bytes())
old = Font((w / 'font_samples_v2/B2_Medium_white_core_16px.uf').read_bytes())
elf = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(elf[1062088:1062096])
face = Path(_ptp_config.value('input_3fa723fff7'))
text = '世界時間主名前私心愛'
rows = [('Original', orig), ('Previous B2: 1.25px outline', old)]
for outline in [1.5, 1.625, 1.75, 2.0]:
    rep = {}
    failed = []
    for c in text:
        width, height, _, _ = orig.record(orig.index(c))
        try:
            rep[c] = bake(c, face, width, height, pal, outline=outline, sample_scale=32, core_saturation=0.55, fill_gamma=0.85, minimum_fill_index=0)
        except AssertionError as exc:
            failed.append(str(exc))
    print('outline', outline, 'passed', len(rep), 'failures', failed, flush=True)
    if not failed:
        rows.append((f'{outline}px outline, 32x raster, full AA ramp', Font(orig.replace_sample(rep))))
im = Image.new('RGB', (1150, 145 * len(rows)), '#46505b')
dr = ImageDraw.Draw(im)
ui = ImageFont.truetype(_ptp_config.value('input_9442115b9d'), 20)
for i, (label, font) in enumerate(rows):
    dr.text((20, i * 145 + 6), label, font=ui, fill='white')
    h = collections.Counter((k for c in text for row in font.indices(c) for k in row))
    print(label, 'hist', dict(sorted(h.items())), flush=True)
    line = Image.new('RGBA', (220, 25))
    for n, c in enumerate(text):
        line.alpha_composite(font.image(c, pal), (n * 22, 0))
    line = line.resize((880, 100), Image.Resampling.NEAREST)
    im.paste(line, (20, i * 145 + 35), line)
im.save(w / 'outline_probe_v3.png')
