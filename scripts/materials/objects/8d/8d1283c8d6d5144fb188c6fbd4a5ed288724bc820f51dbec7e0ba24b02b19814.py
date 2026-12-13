import _ptp_source_config_c2377310ae as _ptp_config
from collections import Counter
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import sqlite3
import sys
import zipfile
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image, ImageDraw, ImageFont, ImageChops
from fontTools.ttLib import TTFont
SAMPLE = '春夏秋冬花月山水天地'
PUNCTUATION = '，。！？；：「」……——'
CONTINUOUS = '春天的夜晚，花开了。……——'
FACE = FONTS / 'TYB_MAIN_ChillRound_official_20261204/v3.200/ChillRoundFRegular.otf'
SIZE = 23
STROKE = 0.375
OVERSAMPLE = 8

def glyph_mask(atlas, glyph):
    uv = glyph['uv']
    box = (round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height))
    crop = atlas.crop(box)
    if glyph['flipped']:
        crop = crop.transpose(Image.Transpose.ROTATE_90)
    else:
        crop = crop.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    assert crop.size == (round(glyph['vert']['width']), round(-glyph['vert']['height']))
    return crop

def raster(character):
    mask = Image.new('L', (32 * OVERSAMPLE, 36 * OVERSAMPLE))
    face = ImageFont.truetype(str(FACE), SIZE * OVERSAMPLE)
    ImageDraw.Draw(mask).text((4 * OVERSAMPLE, 26 * OVERSAMPLE), character, font=face, fill=255, anchor='ls', stroke_width=round(STROKE * OVERSAMPLE), stroke_fill=255)
    assert mask.crop((0, 0, mask.width, 1)).getbbox() is None
    assert mask.crop((0, mask.height - 1, mask.width, mask.height)).getbbox() is None
    assert mask.crop((0, 0, 1, mask.height)).getbbox() is None
    assert mask.crop((mask.width - 1, 0, mask.width, mask.height)).getbbox() is None
    return mask.resize((32, 36), Image.Resampling.LANCZOS)

def render(atlas, records, text, decorated=False):
    records = {g['index']: g for g in records}
    width = sum((round(records[ord(c)]['advance']) for c in text)) + 16
    mask = Image.new('L', (width, 44))
    cursor = 8
    for character in text:
        glyph = records[ord(character)]
        crop = glyph_mask(atlas, glyph)
        x = cursor + round(glyph['vert']['x'])
        y = 28 - round(glyph['vert']['y'])
        placement = Image.new('L', mask.size)
        placement.paste(crop, (x, y))
        mask = ImageChops.lighter(mask, placement)
        cursor += round(glyph['advance'])
    result = Image.new('RGB', mask.size, (246, 244, 239))
    if decorated:
        for offset, color in (((-1, -1), (86, 76, 91)), ((1, 1), (86, 76, 91))):
            shifted = Image.new('L', mask.size)
            shifted.paste(mask, offset)
            result.paste(color, (0, 0), shifted)
    result.paste((27, 32, 43), (0, 0), mask)
    return result

def main():
    preview = WORK / 'font_preview'
    preview.mkdir(exist_ok=True)
    baseline = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    original_font = next((o for o in baseline.objects if o.type.name == 'Font')).read_typetree()
    original_texture = next((o for o in baseline.objects if o.path_id == original_font['m_Texture']['m_PathID'])).read().image.getchannel('A')
    characters = sorted(set(SAMPLE + PUNCTUATION + CONTINUOUS), key=ord)
    native_characters = {g['index']: g for g in original_font['m_CharacterRects']}
    candidate_texture = Image.new('L', (512, 256))
    candidate_glyphs = []
    for i, character in enumerate(characters):
        x, y = (i % 12 * 40 + 2, i // 12 * 44 + 2)
        mask = raster(character)
        candidate_texture.paste(mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        candidate_glyphs.append({'index': ord(character), 'uv': {'x': x / 512, 'y': 1 - y / 256, 'width': 32 / 512, 'height': -36 / 256}, 'vert': {'x': -4.0, 'y': 26.0, 'width': 32.0, 'height': -36.0}, 'advance': native_characters.get(ord(character), {}).get('advance', 22.0), 'flipped': False})
    candidate = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    font_obj = next((o for o in candidate.objects if o.type.name == 'Font'))
    tree = font_obj.read_typetree()
    tree['m_CharacterRects'] = candidate_glyphs
    font_obj.save_typetree(tree)
    texture_obj = next((o for o in candidate.objects if o.path_id == tree['m_Texture']['m_PathID']))
    texture = texture_obj.read()
    native_image = Image.new('RGBA', candidate_texture.size, 'white')
    native_image.putalpha(candidate_texture)
    texture.image = native_image
    texture.save()
    target = preview / 'font_sample.resources.assets'
    target.write_bytes(font_obj.assets_file.save())
    reopened = UnityPy.load(str(target))
    written_font = next((o for o in reopened.objects if o.type.name == 'Font')).read_typetree()
    written_texture = next((o for o in reopened.objects if o.path_id == written_font['m_Texture']['m_PathID'])).read().image.getchannel('A')
    assert written_texture.size == (512, 256)
    written_records = {g['index']: g for g in written_font['m_CharacterRects']}
    sample_proof = {}
    for character in characters:
        actual = glyph_mask(written_texture, written_records[ord(character)])
        assert actual.tobytes() == raster(character).tobytes(), character
        sample_proof[character] = {'glyph': written_records[ord(character)], 'alpha_sha256': hashlib.sha256(actual.tobytes()).hexdigest()}
    canvas = Image.new('RGB', (1360, 940), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 21)
    title_font = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Medium.otf'), 30)
    draw.text((35, 24), 'TOKYO ヤマノテ BOYS MAIN DISC · 字库对比', font=title_font, fill=(27, 32, 43))
    draw.text((35, 74), '同样十字：春夏秋冬花月山水天地  ｜ 原版纹理取样 / 候选字库写入后回读', font=label_font, fill=(80, 85, 96))
    original = render(original_texture, original_font['m_CharacterRects'], SAMPLE)
    proposed = render(written_texture, written_font['m_CharacterRects'], SAMPLE)
    draw.text((35, 133), '原版：FOT-Humming Std E  / 字库 22 px', font=label_font, fill=(27, 32, 43))
    canvas.paste(original, (640, 112))
    draw.text((35, 196), '拟用：寒蝉全圆体 Regular / 栅格 23 px + 轻加粗 0.375 px', font=label_font, fill=(27, 32, 43))
    canvas.paste(proposed, (640, 175))
    draw.text((35, 255), '4 倍像素放大 · 原版', font=label_font, fill=(27, 32, 43))
    canvas.paste(original.resize((original.width * 4, original.height * 4), Image.Resampling.NEAREST), (310, 248))
    draw.text((35, 426), '4 倍像素放大 · 拟用', font=label_font, fill=(27, 32, 43))
    canvas.paste(proposed.resize((proposed.width * 4, proposed.height * 4), Image.Resampling.NEAREST), (310, 419))
    draw.text((35, 607), '标点检查：逗号、句号贴近基线；省略号、破折号保留各自位置', font=label_font, fill=(27, 32, 43))
    punc = render(written_texture, written_font['m_CharacterRects'], PUNCTUATION)
    canvas.paste(punc.resize((punc.width * 2, punc.height * 2), Image.Resampling.NEAREST), (40, 645))
    draw.text((700, 652), '连续文字 / 保留原版双层偏移效果', font=label_font, fill=(27, 32, 43))
    sentence = render(written_texture, written_font['m_CharacterRects'], CONTINUOUS, decorated=True)
    canvas.paste(sentence.resize((sentence.width * 2, sentence.height * 2), Image.Resampling.NEAREST), (680, 695))
    draw.text((35, 826), '保留原版字符步长、逻辑字号、行距与描边/阴影设置；23 px 为字库栅格校准值。', font=label_font, fill=(80, 85, 96))
    draw.text((35, 866), '这是实际字库静态回读预览，不是游戏运行截图。', font=label_font, fill=(80, 85, 96))
    output = DURABLE / '字体对比_十字与标点_待确认.png'
    canvas.save(output)
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        rows = list(db.execute('SELECT id, source, machineTrans FROM artificialtrans'))
    needed = set(''.join((json.loads(row[2])['rengong'] for row in rows)))
    cmap = TTFont(FACE).getBestCmap()
    valid = set((c for c in needed if not c.isspace() and c != '�'))
    missing = sorted((c for c in valid if ord(c) not in cmap))
    assert not missing
    malformed = [{'id': row[0], 'source': row[1], 'translation': json.loads(row[2])['rengong']} for row in rows if '�' in row[2]]
    corrected = {'30281': {'source': 'いろいろと物騒な世の中だが、心配はいらない。', 'translation': '这世道各种不太平，不过你不用担心。', 'reason': '移除数据库损坏的替换字符；翻译校对阶段修正，排版阶段不改正文。', 'provenance': 'direct_model_review'}}
    save(WORK / 'translation_corrections.json', corrected)
    report = {'preview': str(output), 'sample_assets': str(target), 'sample_assets_sha256': sha(target), 'font': str(FACE), 'font_sha256': sha(FACE), 'sample': SAMPLE, 'raster_size': SIZE, 'fill_stroke_pixels': STROKE, 'native_font_size': 22, 'native_line_spacing': 44, 'native_advance_preserved': True, 'sample_readback_proof': sample_proof, 'database_rows': len(rows), 'database_normal_visible_characters': len(valid), 'missing_database_normal_visible_characters': missing, 'invalid_translation_rows': malformed, 'all_supplemental_translation_complete': False, 'final_game_coverage_verified': False, 'runtime_tested': False, 'approval_status': 'awaiting_user'}
    save(DURABLE / '字体预览与覆盖核验.json', report)
    log(f"{_ptp_config.value('text_data_961d091528')}{len(rows)}条、{len(valid)}个有效可见字符全部覆盖；1条损坏译文已登记修正。界面补译完成后还需对最终全文重验，不提前宣称全游戏完成。等待用户确认字体后制作完整补丁。")
    print(json.dumps({k: v for k, v in report.items() if k != 'sample_readback_proof'}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
