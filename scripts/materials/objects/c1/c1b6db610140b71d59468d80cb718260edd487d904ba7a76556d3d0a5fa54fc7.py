raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import struct, json
from PIL import Image, ImageFont, ImageDraw
p = Path(_ptp_config.value('input_03780cf43b'))
chars = '人心山水木金日月空花'
for profile, atlas in [('KERNING.BIN', 'FONT.DDS'), ('KERNING_ENTRY.BIN', 'FONT_ENTRY.DDS'), ('KERNING_NAME.BIN', 'FONT_NAME.DDS'), ('KERNING_NAME_W.BIN', 'FONT_NAME_W.DDS')]:
    d = (p / f'original_{profile}').read_bytes()
    rows = {struct.unpack_from('<I', d, 4 + i * 28)[0]: d[4 + i * 28:4 + (i + 1) * 28] for i in range(struct.unpack_from('<I', d)[0])}
    im = Image.open(p / f'original_{atlas}').convert('RGBA')
    values = {}
    for c in chars:
        row = rows[int.from_bytes(c.encode().ljust(3, b'\x00'), 'big')]
        box = tuple((round(v * 8192) for v in struct.unpack_from('<4f', row, 12)))
        tile = im.crop(box)
        fill = Image.new('L', tile.size)
        fill.putdata([255 if a >= 128 and min(r, g, b) >= 180 else 0 for r, g, b, a in tile.getdata()])
        values[c] = {'cell': tile.size, 'ink': tile.getchannel('A').point(lambda x: 255 if x >= 64 else 0).getbbox(), 'fill': fill.getbbox(), 'logical': struct.unpack_from('<HH', row, 8)}
    print(profile, json.dumps(values, ensure_ascii=False))
for weight in ('Regular', 'SemiBold', 'Heavy'):
    f = ImageFont.truetype(str(Path(_ptp_config.value('input_b121a6aa2d')) / f'SourceHanSerifSC-{weight}.otf'), 52)
    print(weight, 'metrics', f.getmetrics(), 'bbox', [(c, f.getbbox(c, anchor='ls'), f.getlength(c)) for c in chars])
