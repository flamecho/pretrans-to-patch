"""Write a sample-only native font resource and decode its actual UV glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import copy
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import UnityPy
from UnityPy.export.Texture2DConverter import image_to_texture2d
from analyze_resources import framework
from project import *
SAMPLE = '天地世界王子公主人心'
NUMBERS = '0123456789'
SUPPLEMENT = 'Agjpqy，。！？「」'
FONT_DIR = ROOT / 'resources/fonts/Kannagi_candidates_20261205'
SERIF = FONT_DIR / 'SourceHanSerifSC-Regular.otf'
LATIN = FONT_DIR / 'SourceHanSerifSC-Medium.otf'
LABEL = FONT_DIR / 'SourceHanSansSC-Regular.otf'
OUT = WORK / 'preview_v5'
PARAM = {'cjk_raster': 28.0, 'latin_raster': 28.0, 'supersample': 8, 'embolden': 0.0, 'outline': 0.0, 'vertical_offset': 1.0, 'preserve_source_advances': True}

def font_image(env):
    font, = [o for o in env.objects if o.type.name == 'Font']
    d = font.read_typetree()
    texture = font.assets_file.objects[d['m_Texture']['m_PathID']]
    return (font, d, texture, texture.read().image.getchannel('A'))

def decode(d, atlas, char):
    g = next((g for g in d['m_CharacterRects'] if g['index'] == ord(char)))
    u = g['uv']
    w, h = atlas.size
    box = (round(u['x'] * w), round((1 - u['y']) * h), round((u['x'] + u['width']) * w), round((1 - u['y'] - u['height']) * h))
    assert box[2] > box[0] and box[3] > box[1]
    cut = atlas.crop(box)
    if g['flipped']:
        cut = cut.transpose(Image.Transpose.ROTATE_90)
    else:
        cut = cut.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    return (g, cut)

def bake(char, source_g):
    size = PARAM['latin_raster'] if ord(char) < 128 else PARAM['cjk_raster']
    path = LATIN if ord(char) < 128 else SERIF
    s = PARAM['supersample']
    origin = (10, 36)
    hi = Image.new('L', (56 * s, 60 * s))
    ImageDraw.Draw(hi).text((origin[0] * s, (origin[1] - PARAM['vertical_offset']) * s), char, font=ImageFont.truetype(str(path), round(size * s)), fill=255, anchor='ls')
    image = hi.resize((56, 60), Image.Resampling.LANCZOS)
    box = image.getbbox()
    assert box
    assert box[0] > 2 and box[1] > 2 and (box[2] < 54) and (box[3] < 58)
    box = (box[0] - 1, box[1] - 1, box[2] + 1, box[3] + 1)
    tile = image.crop(box)
    src_vert = source_g['vert']
    native_size = (max(1, round(abs(src_vert['width']))), max(1, round(abs(src_vert['height']))))
    tile = tile.resize(native_size, Image.Resampling.LANCZOS)
    vert = copy.deepcopy(src_vert)
    return (tile, vert)

def place(d, atlas, text, scale=1):
    canvas = Image.new('L', (math.ceil(sum((next((g['advance'] for g in d['m_CharacterRects'] if g['index'] == ord(c))) for c in text)) * scale + 20), math.ceil(50 * scale)))
    x = 10.0
    for char in text:
        g, tile = decode(d, atlas, char)
        v = g['vert']
        size = (max(1, round(abs(v['width']) * scale)), max(1, round(abs(v['height']) * scale)))
        if tile.size != size:
            tile = tile.resize(size, Image.Resampling.BILINEAR)
        at = (round(x + v['x'] * scale), round((30 - v['y']) * scale))
        layer = Image.new('L', canvas.size)
        layer.paste(tile, at)
        canvas = Image.fromarray(np.maximum(np.asarray(canvas), np.asarray(layer)))
        x += g['advance'] * scale
    return canvas

def draw_line(target, d, atlas, text, xy, scale, color, bg):
    mask = place(d, atlas, text, scale)
    ink = Image.new('RGB', mask.size, color)
    base = Image.new('RGB', mask.size, bg)
    base.paste(ink, (0, 0), mask)
    target.paste(base, xy)

def main():
    OUT.mkdir(exist_ok=True)
    original_env = framework(WORK / 'original/Data/data.unity3d')
    original_font, source, texture, atlas = font_image(original_env)
    source_map = {g['index']: g for g in source['m_CharacterRects']}
    chars = ''.join(dict.fromkeys(SAMPLE + NUMBERS + SUPPLEMENT))
    candidate = copy.deepcopy(source)
    sample_atlas = Image.new('L', (1024, 128))
    records = []
    expected = {}
    x = 2
    y = 2
    for char in chars:
        tile, vert = bake(char, source_map[ord(char)])
        if x + tile.width + 2 > sample_atlas.width:
            x = 2
            y += 48
        assert y + tile.height + 2 < sample_atlas.height
        sample_atlas.paste(tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        g = {'index': ord(char), 'uv': {'x': x / 1024, 'y': 1 - y / 128, 'width': tile.width / 1024, 'height': -tile.height / 128}, 'vert': vert, 'advance': source_map[ord(char)]['advance'], 'flipped': False}
        records.append(g)
        expected[char] = digest(tile.tobytes())
        x += tile.width + 3
    candidate.update(m_Name='Kannagi_CN_Preview_v5', m_FontNames=['Kannagi_CN_Preview_v5'], m_CharacterRects=records, m_KerningValues=[])
    original_font.save_typetree(candidate)
    td = texture.read_typetree()
    rgba = Image.new('RGBA', sample_atlas.size, (255, 255, 255, 255))
    rgba.putalpha(sample_atlas)
    encoded, fmt = image_to_texture2d(rgba, 1, texture.platform, td.get('m_PlatformBlob'))
    td.update(m_Width=1024, m_Height=128, m_CompleteImageSize=len(encoded), m_TextureFormat=int(fmt), m_MipCount=1, **{'image data': encoded}, m_StreamData={'offset': 0, 'size': 0, 'path': ''})
    texture.save_typetree(td)
    binary = next(iter(original_env.files.values())).save(packer='original')
    native_path = OUT / 'sample_only.unity3d'
    native_path.write_bytes(binary)
    _, written, _, actual = font_image(framework(native_path))
    assert actual.tobytes() == sample_atlas.tobytes()
    for char in chars:
        g, tile = decode(written, actual, char)
        assert digest(tile.tobytes()) == expected[char], char
    _, source, _, atlas = font_image(framework(WORK / 'original/Data/data.unity3d'))
    reference = Image.new('RGB', (1180, 900), '#f4f1e8')
    draw = ImageDraw.Draw(reference)
    ui = ImageFont.truetype(str(LABEL), 22)
    title = ImageFont.truetype(str(LABEL), 30)
    draw.text((30, 15), '神凪ノ杜 五月雨綴り · 原生字库十字符对照', font=title, fill='#262626')
    draw.text((30, 59), '预览字库写入后回读 · 同字、同进位 · 保留原28导入字号和52正文设置', font=ui, fill='#4b4b4b')
    sections = [('汉字：原版 TsukuOldMin R／Greco 字库', source, atlas, SAMPLE, 110), ('汉字：拟用 思源宋体 SC Regular 400', written, actual, SAMPLE, 270), ('数字：原版 Greco 字库', source, atlas, NUMBERS, 435), ('数字：拟用 思源宋体 SC Medium 500', written, actual, NUMBERS, 575)]
    for label, d, a, text, y in sections:
        draw.text((30, y), label, font=ui, fill='#313131')
        draw_line(reference, d, a, text, (30, y + 33), 2.8, '#222222', '#f4f1e8')
        draw.text((880, y + 40), '原始图集尺寸', font=ui, fill='#555555')
        draw_line(reference, d, a, text, (875, y + 67), 1, '#222222', '#f4f1e8')
    draw.text((30, 732), '辅检：西文下伸部与标点（上原版，下拟用）', font=ui, fill='#313131')
    draw_line(reference, source, atlas, SUPPLEMENT, (30, 768), 1.4, '#222222', '#f4f1e8')
    draw_line(reference, written, actual, SUPPLEMENT, (30, 825), 1.4, '#222222', '#f4f1e8')
    image_path = OUT / '字体十字对照.png'
    reference.save(image_path)
    colors = Image.new('RGB', (1180, 525), '#f4f1e8')
    c = ImageDraw.Draw(colors)
    c.text((30, 14), '相同字形的黑字／白字预览（不额外添加描边）', font=title, fill='#222222')
    c.text((30, 60), '左原版 / 右拟用；原版字号、字距与字形定位；CPU预览，尚未游戏实测', font=ui, fill='#555555')
    for row, (bg, fg) in enumerate([('#eeeae1', '#000000'), ('#34353a', '#ffffff')]):
        y = 115 + row * 205
        c.rectangle((15, y, 1165, y + 195), fill=bg)
        for col, (d, a, label) in enumerate([(source, atlas, '原版'), (written, actual, '拟用')]):
            c.text((30 + col * 565, y + 8), label, font=ui, fill=fg)
            draw_line(colors, d, a, SAMPLE, (20 + col * 565, y + 40), 52 / 28, fg, bg)
            draw_line(colors, d, a, NUMBERS, (20 + col * 565, y + 126), 52 / 28, fg, bg)
    colors.save(OUT / '黑白显示对照.png')
    needed = set((WORK / 'required_preflight_characters.txt').read_text('utf-8'))
    visible = {c for c in needed if ord(c) >= 32 and c not in '\ufeff\u200b'}
    serif_cmap = TTFont(SERIF).getBestCmap()
    latin_cmap = TTFont(LATIN).getBestCmap()
    missing = [c for c in sorted(visible) if ord(c) not in (latin_cmap if ord(c) < 128 else serif_cmap)]
    proof = {'sample': SAMPLE, 'sample_count': 10, 'digits_sample': NUMBERS, 'parameters': PARAM, 'original_font': source['m_Name'], 'original_font_names': source['m_FontNames'], 'proposed_cjk_and_punctuation_face': '思源宋体 SC Regular 400', 'proposed_latin_and_digit_face': '思源宋体 SC Medium 500', 'font_version': '2.003R', 'font_license': 'SIL Open Font License 1.1', 'native_quad_preserved': 'Each replacement bitmap is fitted into the original per-character quad; source advance, bearings, and baseline are retained', 'native_sample_path': str(native_path), 'native_sample_sha256': digest(binary), 'sample_pixels': expected, 'reopened_pixels_identical': True, 'source_resource_sha256': file_sha(WORK / 'original/Data/data.unity3d'), 'preview_font_sources': load(FONT_DIR / 'Kannagi_font_sources.json'), 'original_cjk_advance': 28, 'original_ascii_advance': 14, 'stored_import_size': source['m_FontSize'], 'body_reference_size': 52, 'black_white_colors': True, 'new_baked_outline': 0, 'new_synthetic_bold': 0, 'source_uv_sampling': 'CharacterInfo corner mapping: flipped glyphs rotate 90 CCW; unflipped negative-height UVs flip vertically', 'nonvisible_input_controls_excluded': ['U+200B zero-width space', 'U+FEFF BOM'], 'visible_union_preflight_count': len(visible), 'missing_preflight': missing, 'approved': False, 'runtime_tested': False, 'not_a_release': 'sample-only native resource, not distributed or installed'}
    save(OUT / 'preview_proof.json', proof)
    for p in [image_path, OUT / '黑白显示对照.png', OUT / 'preview_proof.json']:
        (REPORT / p.name).write_bytes(p.read_bytes())
    progress(f'十字预览字库已写入并独立回读，含10汉字及10数字，原28导入字号和52正文设置保留；候选字形预检查缺{len(missing)}字，等待用户预览确认。')
if __name__ == '__main__':
    main()
