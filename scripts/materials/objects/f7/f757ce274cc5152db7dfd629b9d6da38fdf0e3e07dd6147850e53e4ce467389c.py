raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter
root = Path(_ptp_config.value('input_5d82be0bc6'))
sys.path.insert(0, str(root / '.deps' / 'python'))
sys.path.insert(0, _ptp_config.value('input_f12e83313d'))
from shini_font_layout import baseline_glyph
font_path = Path(_ptp_config.value('input_0d3e546354'))
font = ImageFont.truetype(str(font_path), 48)
canvas = Image.new('RGB', (1050, 420), (248, 247, 244))
draw = ImageDraw.Draw(canvas)
title = ImageFont.truetype(_ptp_config.value('input_6413170c0b'), 21)
small = ImageFont.truetype(_ptp_config.value('input_6413170c0b'), 16)
scale = 6

def resized_part(char, width, filter_size):
    tile = baseline_glyph(font, char, cell=50, sample_width=50)
    box = tile.getbbox()
    cropped = tile.crop((box[0], box[1], box[2], box[3]))
    resized = cropped.resize((width, cropped.height), Image.Resampling.LANCZOS)
    if filter_size:
        resized = resized.filter(ImageFilter.MaxFilter(filter_size))
    return resized

def compose(left_width, right_width, filter_size):
    fish = resized_part('鱼', left_width, filter_size)
    jiang = resized_part('将', right_width, filter_size)
    tile = Image.new('L', (50, 50))
    x_left = max(0, (50 - (left_width + 1 + right_width)) // 2)
    x_right = x_left + left_width + 1
    tile.paste(fish, (x_left, 0))
    tile.paste(jiang, (x_right, 0))
    return (tile, (x_left, x_right))
variants = [('glyph from font', baseline_glyph(font, '鱼', 50, 50), None), ('glyph from font', baseline_glyph(font, '将', 50, 50), None), ('鳉: compact 17/29, no stroke growth', *compose(17, 29, 0)), ('鳉: balanced 18/28, 1px max filter', *compose(18, 28, 3)), ('鳉: open 19/27, 1px max filter', *compose(19, 27, 3))]
for index, (label, tile, extra) in enumerate(variants):
    col = index % 5
    draw.text((col * 205 + 4, 20), label, font=small, fill=(35, 38, 42))
    preview = Image.new('RGB', (50, 50), (248, 247, 244))
    preview.paste((30, 32, 36), (0, 0, 50, 50), tile)
    canvas.paste(preview.resize((50 * scale, 50 * scale), Image.Resampling.NEAREST), (col * 205 + 4, 65))
    draw.rectangle((col * 205 + 4, 65, col * 205 + 4 + 50 * scale - 1, 65 + 50 * scale - 1), outline=(205, 202, 194))
    if extra is not None:
        draw.text((col * 205 + 4, 65 + 50 * scale + 10), f'part x={extra}', font=small, fill=(70, 73, 78))
draw.text((18, 395), '部件均由寒蝉全圆体 Regular 400 栅格化；只对缺失的复合字做左右部件组合。', font=small, fill=(74, 77, 82))
out = root / 'font_preview' / 'missing_glyph_composition.png'
canvas.save(out)
print(out)
