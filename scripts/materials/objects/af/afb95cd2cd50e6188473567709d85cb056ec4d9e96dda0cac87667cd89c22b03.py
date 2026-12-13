import json
import sys
from project import *
sys.path.insert(0, str(DEPS))
from PIL import Image, ImageDraw, ImageFont, ImageFilter

def main():
    out = Image.new('RGB', (1380, 700), (246, 244, 239))
    draw = ImageDraw.Draw(out)
    label = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 18)
    sample = '春夏秋冬花月山水天地'
    source = json.loads((WORK / 'fonts_original/resources.assets_4384_metadata.json').read_text('utf-8'))
    glyphs = {g['index']: g for g in source['m_CharacterRects']}
    for i, c in enumerate(sample):
        crop = Image.open(WORK / 'fonts_original' / f'correct_glyph_{ord(c):04X}.png')
        cell = Image.new('L', (32, 32))
        g = glyphs[ord(c)]
        cell.paste(crop, (round(4 + g['vert']['x']), round(24 - g['vert']['y'])))
        out.paste((25, 31, 42), (340 + i * 90, 30), cell.resize((80, 80), Image.Resampling.NEAREST))
    draw.text((20, 55), '原版 Humming E / 22 px', font=label, fill=(25, 31, 42))
    faces = FONTS / 'TYB_MAIN_ChillRound_official_20261204/v3.200'
    for row, (name, size, bold) in enumerate([('Regular', 22, 0), ('Regular', 23, 0), ('Regular', 23, 0.25), ('Regular', 23, 0.5), ('Bold', 22, 0), ('Bold', 23, 0)]):
        face = ImageFont.truetype(str(faces / f'ChillRoundF{name}.otf'), size * 8)
        for i, c in enumerate(sample):
            mask = Image.new('L', (256, 256))
            ImageDraw.Draw(mask).text((32, 192), c, font=face, fill=255, anchor='ls', stroke_width=round(bold * 8), stroke_fill=255)
            mask = mask.resize((32, 32), Image.Resampling.LANCZOS)
            out.paste((25, 31, 42), (340 + i * 90, 125 + row * 92), mask.resize((80, 80), Image.Resampling.NEAREST))
        draw.text((20, 150 + row * 92), f'寒蝉全圆体 {name} {size}px +{bold}', font=label, fill=(25, 31, 42))
    out.save(WORK / 'fonts_original/v3200_calibration.png')
if __name__ == '__main__':
    main()
