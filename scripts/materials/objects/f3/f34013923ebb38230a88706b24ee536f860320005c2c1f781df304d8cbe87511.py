import json
import sqlite3
import sys
from collections import Counter
from project import *
sys.path.insert(0, str(DEPS))
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
SAMPLE = '春夏秋冬花月山水天地'

def main():
    metadata = json.loads((WORK / 'fonts_original/resources.assets_4384_metadata.json').read_text('utf-8'))
    glyphs = {g['index']: g for g in metadata['m_CharacterRects']}
    atlas = Image.open(WORK / 'fonts_original/FOT-HUMMINGSTD-E_atlas.png').getchannel('A')
    output = Image.new('RGB', (1300, 480), (245, 242, 236))
    draw = ImageDraw.Draw(output)
    label_font = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 18)
    for index, character in enumerate(SAMPLE):
        info = glyphs[ord(character)]
        uv = info['uv']
        crop = atlas.crop((round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height)))
        crop = crop.transpose(Image.Transpose.ROTATE_90 if info['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)
        crop.save(WORK / 'fonts_original' / f'correct_glyph_{ord(character):04X}.png')
        tile = Image.new('L', (32, 32))
        tile.paste(crop, (round(4 + info['vert']['x']), round(24 - info['vert']['y'])))
        output.paste((28, 34, 42), (340 + index * 80, 35), tile.resize((64, 64), Image.Resampling.NEAREST))
    draw.text((20, 55), '原版 Humming E / 22 px', font=label_font, fill=(25, 30, 40))
    candidate = FONTS / 'TYB_MAIN_ChillRound_official_20261204/ChillRoundF.ttf'
    font = TTFont(candidate)
    axes = [{'tag': axis.axisTag, 'min': axis.minValue, 'default': axis.defaultValue, 'max': axis.maxValue} for axis in font['fvar'].axes] if 'fvar' in font else []
    print('OFFICIAL FONT', {str(n): font['name'].getDebugName(n) for n in (1, 2, 4, 5, 6)}, 'axes', axes, flush=True)
    for row, size in enumerate((22, 23, 24, 25)):
        face = ImageFont.truetype(str(candidate), size * 4)
        for index, character in enumerate(SAMPLE):
            tile = Image.new('L', (128, 128))
            ImageDraw.Draw(tile).text((16, 96), character, font=face, fill=255, anchor='ls')
            tile = tile.resize((32, 32), Image.Resampling.LANCZOS)
            output.paste((28, 34, 42), (340 + index * 80, 115 + row * 80), tile.resize((64, 64), Image.Resampling.NEAREST))
        draw.text((20, 135 + row * 80), f'寒蝉全圆体 默认 / {size} px', font=label_font, fill=(25, 30, 40))
    output.save(WORK / 'fonts_original/size_calibration.png')
    cmap = font.getBestCmap()
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        corrupt = list(db.execute('SELECT id, source, machineTrans FROM artificialtrans WHERE machineTrans LIKE ?', ('%�%',)))
        chars = set(''.join((json.loads(row[0])['rengong'] for row in db.execute('SELECT machineTrans FROM artificialtrans'))))
    missing_native = ''.join((chr(cp) for cp in sorted(glyphs) if cp not in cmap and (not chr(cp).isspace())))
    report = {'candidate': str(candidate), 'axes': axes, 'needed_from_database': len(chars), 'missing_database_characters': ''.join(sorted((c for c in chars if not c.isspace() and ord(c) not in cmap))), 'corrupt_translation_rows': corrupt, 'native_font_characters_not_in_candidate': missing_native, 'native_missing_count': len(missing_native)}
    save(DURABLE / '字体覆盖与译库损坏排查.json', report)
    print(json.dumps(report, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
