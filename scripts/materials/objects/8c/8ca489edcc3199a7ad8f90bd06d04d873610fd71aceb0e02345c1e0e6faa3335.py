"""Appearance-only comparison: continuous contour versus displaced shadow copies.

Reads actual stored glyph masks. This does NOT establish or alter a native
Alpha8/8MiB implementation and must not be labelled an in-game preview.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from empty_common import *
from correct_effect_preview import read_font
from PIL import Image, ImageDraw, ImageFont, ImageChops
import math

def glyph_mask(font, char):
    atlas, records = font
    record = records[ord(char)]
    uv = record['uv']
    box = (round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height))
    mask = atlas.crop(box).transpose(Image.Transpose.ROTATE_90 if record['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)
    return (mask, record)

def sentence_mask(font, text):
    mask = Image.new('L', (round(sum((font[1][ord(c)]['advance'] for c in text))) + 24, 44))
    pen = 12.0
    for char in text:
        glyph, record = glyph_mask(font, char)
        plane = Image.new('L', mask.size)
        plane.paste(glyph, (round(pen + record['vert']['x']), 29 - round(record['vert']['y'])))
        mask = ImageChops.lighter(mask, plane)
        pen += record['advance']
    return mask

def round_expansion(mask, radius):
    factor = 8
    high = mask.resize((mask.width * factor, mask.height * factor), Image.Resampling.BILINEAR)
    expanded = Image.new('L', high.size)
    distance = radius * factor
    n = math.ceil(distance)
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            if dx * dx + dy * dy > distance * distance:
                continue
            shifted = Image.new('L', high.size)
            shifted.paste(high, (dx, dy))
            expanded = ImageChops.lighter(expanded, shifted)
    return expanded.resize(mask.size, Image.Resampling.LANCZOS)

def paint(mask, background, continuous):
    result = Image.new('RGBA', mask.size, (*background, 255))
    if continuous:
        expanded = round_expansion(mask, 1.0)
        gray = Image.new('RGBA', mask.size, (128, 128, 128, 255))
        gray.putalpha(expanded)
        result = Image.alpha_composite(result, gray)
    else:
        for dx, dy, rgb in [(-1, -1, 128), (1, 1, 200)]:
            layer = Image.new('RGBA', mask.size, (rgb, rgb, rgb, 255))
            layer.putalpha(mask)
            result.alpha_composite(layer, (dx, dy))
    white = Image.new('RGBA', mask.size, (255, 255, 255, 255))
    white.putalpha(mask)
    return Image.alpha_composite(result, white).convert('RGB')

def main():
    target = DOC / '连续描边与偏移阴影_外观目标小样.png'
    assert not target.exists()
    actual = read_font(DUAL / 'alpha8/full_native8_A_verified/sealed_readback/main/Media/resources.assets', 4384)
    font = ImageFont.truetype(_ptp_config.value('input_1146f43b85'), 20)
    small = ImageFont.truetype(_ptp_config.value('input_1146f43b85'), 16)
    image = Image.new('RGB', (1600, 1000), 'white')
    draw = ImageDraw.Draw(image)
    draw.text((24, 16), '连续描边与偏移阴影分开对照（仅外观目标，未写入游戏）', font=font, fill='#171c24')
    reference = Image.open(DOC / '用户提供的原版文字效果.png').convert('RGB')
    image.paste(reference, (24, 54))
    draw.text((24, 279), '下方使用当前中文补丁实际字形；白色填充保持，比较周围灰色的形状。', font=small, fill='#444444')
    texts = ['春夏秋冬花月山水天地', '这当然了，难得的休息日，']
    for row, (title, continuous) in enumerate([('偏移阴影：灰色副本沿两个方向偏移', False), ('连续描边目标：灰边包围笔画，白色笔画保持原位置', True)]):
        y = 320 + row * 280
        draw.text((24, y), title, font=font, fill='#171c24')
        for col, bg in enumerate([(255, 255, 255), (240, 234, 217), (38, 43, 50)]):
            x = 24 + col * 520
            normal = paint(sentence_mask(actual, texts[0]), bg, continuous)
            image.paste(normal, (x, y + 40))
            image.paste(normal.resize((normal.width * 2, normal.height * 2), Image.Resampling.NEAREST), (x, y + 90))
            image.paste(paint(sentence_mask(actual, texts[1]), bg, continuous), (x, y + 190))
    draw.text((24, 916), '连续描边小样：约1个字库像素、RGB(128,128,128)、圆形扩展；未叠加额外偏移阴影。', font=small, fill='#444444')
    draw.text((24, 945), 'CPU 外观示意，不是原生游戏渲染验证；实现方式与原版8MiB约束仍需单独验证。', font=small, fill='#444444')
    image.save(target)
    save(DOC / '连续描边小样状态.json', dict(status='APPEARANCE_PREVIEW_ONLY_NATIVE_IMPLEMENTATION_UNRESOLVED', preview=str(target), sample=texts[0], characters=10, source='Actual stored Alpha8 masks from delivered MAIN v0.2.4', outline_radius_in_atlas_pixels=1.0, outline_rgb=[128, 128, 128], separate_shifted_shadow=False, native_game_font_modified=False, native_code_modified=False, full_bake_done=False, original_8mib_implementation_verified=False, runtime_tested=False))
    log(_ptp_config.value('text_data_a18dfde45f'))
    print(target)
if __name__ == '__main__':
    main()
