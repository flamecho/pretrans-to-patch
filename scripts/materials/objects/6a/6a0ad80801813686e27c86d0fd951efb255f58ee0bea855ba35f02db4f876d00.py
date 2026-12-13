"""Write ten-glyph native UF5 candidates and compare independently decoded ink."""
import _ptp_source_config_ff0a6e10c6 as _ptp_config
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from jewelic_uf import read_font, write_font, decode_record, encode_indices, image, palette
FONTS = Path(_ptp_config.value('input_30f8a79efa'))
SAMPLE = '天地日月山川花草春秋'

def bake(character, source_face, width, height, colors, raster_size, baseline, embolden=0, x_offset=0):
    scale = 8
    padding = 6
    shape = ((width + 2 * padding) * scale, (height + 2 * padding) * scale)
    fill = Image.new('L', shape)
    face = ImageFont.truetype(str(source_face), round(raster_size * scale))
    x = padding + (width - face.getlength(character) / scale) / 2 + x_offset
    y = padding + baseline
    ImageDraw.Draw(fill).text((x * scale, y * scale), character, font=face, anchor='ls', fill=255, stroke_width=round(embolden * scale), stroke_fill=255)
    shadow = Image.new('L', shape)
    shadow.paste(fill, (scale, scale))
    fill = fill.resize((width + 2 * padding, height + 2 * padding), Image.Resampling.LANCZOS)
    shadow = shadow.resize(fill.size, Image.Resampling.LANCZOS)
    outside = np.maximum(np.asarray(fill), np.asarray(shadow)).copy()
    outside[padding:padding + height, padding:padding + width] = 0
    assert int(outside.max()) <= 16, (character, raster_size, baseline, int(outside.max()))
    box = (padding, padding, padding + width, padding + height)
    white = np.asarray(fill.crop(box), dtype=float) / 255
    dark = np.asarray(shadow.crop(box), dtype=float) / 255
    white *= colors[5][3] / 255
    dark *= colors[2][3] / 255
    alpha = white + dark * (1 - white)
    premultiplied = white[..., None] * np.array(colors[5][:3])
    premultiplied += (dark * (1 - white))[..., None] * np.array(colors[2][:3])
    expected = np.concatenate((premultiplied, alpha[..., None] * 255), axis=2)
    native_colors = np.asarray(colors[:8], dtype=float)
    native_colors[:, :3] *= native_colors[:, 3:4] / 255
    distance = ((expected[..., None, :] - native_colors[None, None, :, :]) ** 2).sum(axis=3)
    indices = np.argmin(distance, axis=2).astype('uint8')
    indices[(white == 0) & (dark == 0)] = 7
    packed = encode_indices(indices.tobytes())
    assert decode_record((width, height, 0, packed)) == indices.tobytes()
    return packed

def strip(font):
    glyphs = [image(font, c) for c in SAMPLE]
    line = Image.new('RGBA', (sum((g.width for g in glyphs)), max((g.height for g in glyphs))))
    x = 0
    for glyph in glyphs:
        line.alpha_composite(glyph, (x, 0))
        x += glyph.width
    return line

def main():
    original_bytes = (WORK / 'original/members/system/380').read_bytes()
    original = read_font(original_bytes)
    assert write_font(original) == original_bytes
    output = WORK / 'previews/calibration_v1'
    output.mkdir(exist_ok=False)
    variants = []
    for weight in ('Regular', 'Medium'):
        for size in (16, 17):
            font = deepcopy(original)
            font.records = []
            font.mapping = {}
            settings = {'raster_size': size, 'baseline': 15, 'shadow_offset': [1, 1], 'embolden': 0, 'outline': 0, 'supersample': 8}
            source = FONTS / f'SourceHanSerifSC-{weight}.otf'
            for character in sorted(SAMPLE, key=lambda c: int.from_bytes(c.encode('cp932'), 'big')):
                code = int.from_bytes(character.encode('cp932'), 'big')
                width, height = original.records[original.mapping[code]][:2]
                data = bake(character, source, width, height, palette(original), size, 15)
                font.mapping[code] = len(font.records)
                font.records.append((width, height, 0, data))
            target = output / f'{weight}_{size}px.sample.uf'
            packed = write_font(font)
            target.write_bytes(packed)
            readback = read_font(target.read_bytes())
            assert write_font(readback) == packed
            variants.append({'weight': weight, 'source_font': str(source), 'settings': settings, 'sample_path': str(target), 'sample_sha256': hashlib.sha256(packed).hexdigest(), 'font': readback})
    label_font = ImageFont.truetype(_ptp_config.value('input_07c0a25a01'), 22)
    panel = Image.new('RGB', (1160, 1050), '#3c4054')
    draw = ImageDraw.Draw(panel)
    draw.text((24, 14), 'Jewelic Nightmare PSP — 实际字库十字对照，CPU解码预览', font=label_font, fill='white')
    y = 65
    rows = [('原版 system/380，18×18字格', original)]
    rows.extend(((f"思源宋体 SC {r['weight']}  栅格{r['settings']['raster_size']}px，基线15，原色表/1px投影", r['font']) for r in variants))
    for label, font in rows:
        draw.text((24, y), label, font=label_font, fill='white')
        line = strip(font)
        panel.paste(line, (24, y + 37), line)
        enlarged = line.resize((line.width * 5, line.height * 5), Image.Resampling.NEAREST)
        panel.paste(enlarged, (24, y + 65), enlarged)
        y += 190
    panel.save(output / 'calibration.png')
    for row in variants:
        row.pop('font')
    (output / 'calibration.json').write_text(json.dumps(variants, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(str(output / 'calibration.png'))
if __name__ == '__main__':
    main()
