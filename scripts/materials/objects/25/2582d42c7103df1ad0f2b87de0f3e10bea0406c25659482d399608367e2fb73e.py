raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
import sys, collections
w = Path(_ptp_config.value('input_2fc1bb5e36'))
sys.path[:0] = [str(w), _ptp_config.value('input_6c9a25dfed')]
from garnet_font import Font, palette_from_pair
from PIL import Image, ImageDraw, ImageFont
orig = Font((w / 'font_original.uf').read_bytes())
old = Font((w / 'font_samples_v4/B4_Medium_outline_terminal_aa.uf').read_bytes())
e = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(e[1062088:1062096])
text = '世界時間主名前私心愛'
rows = [('Original', orig), ('B4', old)]
for threshold in [6, 5, 4]:
    rep = {}
    count = 0
    for c in text:
        src = old.indices(c)
        h = len(src)
        width = len(src[0])
        dst = [r[:] for r in src]
        for y in range(h):
            for x in range(width):
                if src[y][x] != 2:
                    continue
                near = sum((0 <= x + dx < width and 0 <= y + dy < h and (pal[src[y + dy][x + dx]][3] >= 128) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy))
                if near >= threshold:
                    dst[y][x] = 3
                    count += 1
        stride = (width + 7) // 8 * 4
        raw = bytearray(stride * h)
        for y in range(h):
            for x in range(width):
                raw[y * stride + x // 2] |= dst[y][x] << (4 if x % 2 == 0 else 0)
        rep[c] = bytes(raw)
    rows.append((f'Heavier edge, supported neighbors >= {threshold}, added {count} opaque pixels', Font(old.replace_sample(rep))))
im = Image.new('RGB', (1140, len(rows) * 170), 'white')
d = ImageDraw.Draw(im)
ui = ImageFont.truetype(_ptp_config.value('input_cab7bb40d5'), 19)
for n, (label, f) in enumerate(rows):
    y = n * 170
    d.text((12, y + 4), label, font=ui, fill='black')
    line = Image.new('RGBA', (220, 25))
    for j, c in enumerate(text):
        line.alpha_composite(f.image(c, pal), (j * 22, 0))
    z = line.resize((880, 100), Image.Resampling.NEAREST)
    im.paste(z, (12, y + 32), z)
    im.paste(line, (12, y + 138), line)
im.save(w / 'B5_heavier_edge_probe.png')
print([r[0] for r in rows])
