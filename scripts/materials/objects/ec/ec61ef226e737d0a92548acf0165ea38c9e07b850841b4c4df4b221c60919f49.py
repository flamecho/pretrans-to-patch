raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import struct, json
from PIL import Image, ImageDraw, ImageFont
p = Path(_ptp_config.value('input_7a0a4e5cde'))
chars = '人心山水木金日月空花'
fonts = [('KERNING.BIN', 'FONT.DDS'), ('KERNING_ENTRY.BIN', 'FONT_ENTRY.DDS'), ('KERNING_NAME.BIN', 'FONT_NAME.DDS'), ('KERNING_NAME_W.BIN', 'FONT_NAME_W.DDS')]
for m, a in fonts:
    d = (p / f'original_{m}').read_bytes()
    n = struct.unpack_from('<I', d)[0]
    rows = {}
    for i in range(n):
        r = d[4 + i * 28:4 + (i + 1) * 28]
        k = struct.unpack_from('<I', r)[0]
        raw = k.to_bytes(4, 'big')[1:]
        try:
            c = raw.rstrip(b'\x00').decode('utf-8')
        except UnicodeDecodeError:
            continue
        if c in chars:
            rows[c] = struct.unpack_from('<IIHH4f', r)
    atlas = Image.open(p / f'original_{a}').convert('RGBA')
    scale = 8192
    tile = Image.new('RGBA', (len(chars) * 160, 250), (48, 48, 48, 255))
    draw = ImageDraw.Draw(tile)
    for i, c in enumerate(chars):
        r = rows[c]
        _, cp932, w, h, x0, y0, x1, y1 = r
        box = tuple((round(v * scale) for v in (x0, y0, x1, y1)))
        crop = atlas.crop(box)
        crop.thumbnail((130, 130), Image.Resampling.NEAREST)
        tile.alpha_composite(crop, (i * 160 + 15, 60))
        draw.text((i * 160 + 60, 20), c, font=ImageFont.truetype(_ptp_config.value('input_c706b20b00'), 28), fill='white', anchor='mm')
    tile.save(p / f'original-glyphs-{m}.png')
    print(m, 'glyphcount', len(rows), 'missing', set(chars) - set(rows), 'example', {c: tuple((round(v, 4) if isinstance(v, float) else v for v in rows[c][2:])) for c in chars[:2]})
