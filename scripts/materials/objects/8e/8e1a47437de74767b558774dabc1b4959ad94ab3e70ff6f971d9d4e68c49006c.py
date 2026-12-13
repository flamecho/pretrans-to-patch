"""Write and reopen a wider-spaced, lighter native font sample for approval."""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
from io import BytesIO
import hashlib
import json
import sqlite3
import sys
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image, ImageDraw, ImageFont, ImageChops
from fontTools.ttLib import TTFont
from build_font_preview import glyph_mask, render, FACE, SAMPLE, PUNCTUATION
SIZE = 23
STROKE = 0.125
OVERSAMPLE = 8
EXTRA_ADVANCE = 3.0
SENTENCE = '夏日的夜晚，花开了。'
CONNECTED_MARKS = {'…', '—', '―', '─'}

def raster(character):
    face = ImageFont.truetype(str(FACE), SIZE * OVERSAMPLE)
    mask = Image.new('L', (32 * OVERSAMPLE, 36 * OVERSAMPLE))
    ImageDraw.Draw(mask).text((4 * OVERSAMPLE, 26 * OVERSAMPLE), character, font=face, fill=255, anchor='ls', stroke_width=round(STROKE * OVERSAMPLE), stroke_fill=255)
    for box in ((0, 0, mask.width, 1), (0, mask.height - 1, mask.width, mask.height), (0, 0, 1, mask.height), (mask.width - 1, 0, mask.width, mask.height)):
        assert mask.crop(box).getbbox() is None, (character, 'clipped')
    return mask.resize((32, 36), Image.Resampling.LANCZOS)

def load_font(path):
    env = UnityPy.load(str(path))
    obj = next((item for item in env.objects if item.type.name == 'Font'))
    font = obj.read_typetree()
    texture = next((item for item in env.objects if item.path_id == font['m_Texture']['m_PathID']))
    return (env, obj, font, texture.read().image.getchannel('A'))

def show_mask(mask, scale):
    base = Image.new('RGB', mask.size, (246, 244, 239))
    base.paste((27, 32, 43), (0, 0), mask)
    return base.resize((mask.width * scale, mask.height * scale), Image.Resampling.NEAREST)

def main():
    log(_ptp_config.value('text_data_4d15af0862'))
    preview_dir = WORK / 'font_preview_v2'
    preview_dir.mkdir(exist_ok=True)
    baseline, baseline_obj, original_font, original_atlas = load_font(WORK / 'psarc/Media/resources.assets')
    _, _, previous_font, previous_atlas = load_font(WORK / 'font_preview/font_sample.resources.assets')
    native_records = {g['index']: g for g in original_font['m_CharacterRects']}
    characters = sorted(set(SAMPLE + PUNCTUATION + SENTENCE), key=ord)
    atlas = Image.new('L', (512, 256))
    records = []
    for index, character in enumerate(characters):
        x, y = (index % 12 * 40 + 2, index // 12 * 44 + 2)
        mask = raster(character)
        atlas.paste(mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        old_advance = native_records.get(ord(character), {}).get('advance', 22.0)
        advance = old_advance if character in CONNECTED_MARKS else old_advance + EXTRA_ADVANCE
        records.append({'index': ord(character), 'uv': {'x': x / 512, 'y': 1 - y / 256, 'width': 32 / 512, 'height': -36 / 256}, 'vert': {'x': -4.0, 'y': 26.0, 'width': 32.0, 'height': -36.0}, 'advance': advance, 'flipped': False})
    env, font_obj, font, _ = load_font(WORK / 'psarc/Media/resources.assets')
    font['m_CharacterRects'] = records
    font_obj.save_typetree(font)
    texture_obj = next((item for item in env.objects if item.path_id == font['m_Texture']['m_PathID']))
    texture = texture_obj.read()
    rgba = Image.new('RGBA', atlas.size, 'white')
    rgba.putalpha(atlas)
    texture.image = rgba
    texture.save()
    sample_path = preview_dir / 'font_sample_v2.resources.assets'
    assert not sample_path.exists(), 'Use a new revision instead of overwriting an existing sample'
    sample_path.write_bytes(font_obj.assets_file.save())
    read_env, _, written_font, written_atlas = load_font(sample_path)
    written_records = {g['index']: g for g in written_font['m_CharacterRects']}
    proof = {}
    for character in characters:
        glyph = written_records[ord(character)]
        actual = glyph_mask(written_atlas, glyph)
        assert actual.tobytes() == raster(character).tobytes(), character
        source_advance = native_records.get(ord(character), {}).get('advance', 22.0)
        expected = source_advance if character in CONNECTED_MARKS else source_advance + EXTRA_ADVANCE
        assert glyph['advance'] == expected
        proof[character] = {'glyph': glyph, 'alpha_sha256': hashlib.sha256(actual.tobytes()).hexdigest()}
    before = {o.path_id: o.get_raw_data() for o in baseline.objects}
    after = {o.path_id: o.get_raw_data() for o in read_env.objects}
    assert set(before) == set(after)
    changed = [pid for pid in before if before[pid] != after[pid]]
    assert set(changed) == {4384, 10}, changed
    for key in original_font:
        if key != 'm_CharacterRects':
            assert written_font[key] == original_font[key], key
    sample_original = render(original_atlas, original_font['m_CharacterRects'], SAMPLE)
    sample_previous = render(previous_atlas, previous_font['m_CharacterRects'], SAMPLE)
    sample_current = render(written_atlas, written_font['m_CharacterRects'], SAMPLE)
    canvas = Image.new('RGB', (1450, 1440), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 22)
    small = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 19)
    title = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Medium.otf'), 30)
    ink = (27, 32, 43)
    muted = (79, 84, 95)
    draw.text((35, 25), 'TOKYO ヤマノテ BOYS MAIN DISC · 字距与笔画调整 v2', font=title, fill=ink)
    draw.text((35, 78), '十字：春夏秋冬花月山水天地  ｜ 各行均来自游戏格式字库的实际回读', font=label, fill=muted)
    rows = [(135, '原版 Humming E', sample_original), (200, '上一版：字距较紧，轻加粗 0.375 px', sample_previous), (265, '调整后：字距增加，轻加粗减至 0.125 px', sample_current)]
    for y, text, image in rows:
        draw.text((35, y), text, font=label, fill=ink)
        canvas.paste(image, (720, y - 13))
    draw.text((35, 340), '4 倍像素放大 · 上一版', font=label, fill=ink)
    canvas.paste(sample_previous.resize((sample_previous.width * 4, sample_previous.height * 4), Image.Resampling.NEAREST), (330, 325))
    draw.text((35, 535), '4 倍像素放大 · 调整后', font=label, fill=ink)
    canvas.paste(sample_current.resize((sample_current.width * 4, sample_current.height * 4), Image.Resampling.NEAREST), (330, 520))
    draw.text((35, 730), '“夏”字内部留白 · 8 倍像素放大', font=label, fill=ink)
    summer_old = glyph_mask(previous_atlas, next((g for g in previous_font['m_CharacterRects'] if g['index'] == ord('夏'))))
    summer_new = glyph_mask(written_atlas, written_records[ord('夏')])
    canvas.paste(show_mask(summer_old, 8), (90, 790))
    canvas.paste(show_mask(summer_new, 8), (410, 790))
    draw.text((140, 1085), '上一版', font=label, fill=ink)
    draw.text((455, 1085), '调整后', font=label, fill=ink)
    draw.text((770, 760), '连续文字 · 调整后（2 倍）', font=label, fill=ink)
    sentence = render(written_atlas, written_font['m_CharacterRects'], SENTENCE)
    canvas.paste(sentence.resize((sentence.width * 2, sentence.height * 2), Image.Resampling.NEAREST), (770, 800))
    draw.text((770, 915), '相同字形 · 带原版偏移效果（2 倍）', font=label, fill=ink)
    decorated = render(written_atlas, written_font['m_CharacterRects'], SENTENCE, decorated=True)
    canvas.paste(decorated.resize((decorated.width * 2, decorated.height * 2), Image.Resampling.NEAREST), (770, 955))
    draw.text((35, 1160), '字库步长：22 → 25（约 +14%）；字形栅格仍为 23 px，不横向拉伸字形。', font=label, fill=muted)
    draw.text((35, 1210), '减轻填充加粗，增加“夏”字内部留白；逗号、句号沿用共同基线。', font=label, fill=muted)
    draw.text((35, 1260), '省略号与成对破折号保持连接所需步长；实际文本框换行需随字距重新核算。', font=label, fill=muted)
    draw.text((35, 1310), '静态字库预览，尚未在游戏中测试；完整补丁等待字体确认后制作。', font=small, fill=muted)
    output = DURABLE / '字体对比_v2_加大字距与清晰夏字_待确认.png'
    assert not output.exists()
    canvas.save(output)
    source_face = TTFont(FACE)
    with sqlite3.connect(WORK / 'translation.sqlite') as db:
        required = set(''.join((json.loads(row[0])['rengong'] for row in db.execute('SELECT machineTrans FROM artificialtrans'))))
    visible = set((c for c in required if not c.isspace() and c != '�'))
    assert all((ord(c) in source_face.getBestCmap() for c in visible))
    old_mass, new_mass = (sum(summer_old.tobytes()), sum(summer_new.tobytes()))
    assert new_mass < old_mass
    report = {'revision': 'v2', 'preview': str(output), 'sample_assets': str(sample_path), 'sample_assets_sha256': sha(sample_path), 'font': str(FACE), 'font_sha256': sha(FACE), 'raster_size': SIZE, 'old_fill_stroke_pixels': 0.375, 'fill_stroke_pixels': STROKE, 'old_fullwidth_advance': 22, 'new_fullwidth_advance': 25, 'extra_advance_pixels_at_font_raster_scale': EXTRA_ADVANCE, 'connected_punctuation_advance_preserved': sorted(CONNECTED_MARKS), 'sample_glyphs': proof, 'only_changed_object_ids': changed, 'summer_old_alpha_sum': old_mass, 'summer_new_alpha_sum': new_mass, 'database_normal_visible_characters': len(visible), 'missing_characters': [], 'all_supplemental_translation_complete': False, 'runtime_tested': False, 'approval_status': 'awaiting_user', 'consumer_followup': 'Objects.Text.GetNextLetterPositonGap_LeftToRight returns GetCharAreaWidth()+GetLetterGap(). Full build must synchronize native positioning, mesh advances and line measurement; preview alone does not establish runtime spacing.'}
    save(DURABLE / '字体预览v2_回读核验.json', report)
    (DURABLE / '字体确认阶段.md').open('a', encoding='utf-8').write(_ptp_config.value('text_data_a5c1e80b1a'))
    log(_ptp_config.value('text_data_78516d93e4'))
    print(json.dumps({key: value for key, value in report.items() if key != 'sample_glyphs'}, ensure_ascii=False))
if __name__ == '__main__':
    main()
