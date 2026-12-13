"""Reduce the v2 sample spacing without changing its approved-direction raster."""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
import hashlib
import json
import sys
from project import *
sys.path.insert(0, str(DEPS))
from PIL import Image, ImageDraw, ImageFont
from build_font_preview import glyph_mask, render, SAMPLE
from revise_font_preview_v2 import load_font, SENTENCE, CONNECTED_MARKS

def main():
    log('按用户最新反馈再缩小一点字距：新建v3，字库全角步长25→24，保留v2的23px栅格和0.125px轻加粗。仅调整字距，不重绘字形；以原生资源重开验证。')
    old_path = WORK / 'font_preview_v2/font_sample_v2.resources.assets'
    folder = WORK / 'font_preview_v3'
    folder.mkdir(exist_ok=True)
    target = folder / 'font_sample_v3.resources.assets'
    assert not target.exists()
    env, font_obj, old_font, old_atlas = load_font(old_path)
    changed_font = deepcopy(old_font)
    for glyph in changed_font['m_CharacterRects']:
        if chr(glyph['index']) not in CONNECTED_MARKS:
            glyph['advance'] -= 1.0
    font_obj.save_typetree(changed_font)
    target.write_bytes(font_obj.assets_file.save())
    read_env, _, current_font, current_atlas = load_font(target)
    assert current_font == changed_font
    _, _, baseline_font, baseline_atlas = load_font(WORK / 'psarc/Media/resources.assets')
    old_records = {g['index']: g for g in old_font['m_CharacterRects']}
    current_records = {g['index']: g for g in current_font['m_CharacterRects']}
    glyph_proof = {}
    for codepoint, glyph in current_records.items():
        old = old_records[codepoint]
        assert all((glyph[key] == old[key] for key in old if key != 'advance'))
        old_mask = glyph_mask(old_atlas, old)
        current_mask = glyph_mask(current_atlas, glyph)
        assert current_mask.tobytes() == old_mask.tobytes()
        expected = old['advance'] if chr(codepoint) in CONNECTED_MARKS else old['advance'] - 1
        assert glyph['advance'] == expected
        glyph_proof[chr(codepoint)] = {'glyph': glyph, 'alpha_sha256': hashlib.sha256(current_mask.tobytes()).hexdigest(), 'same_raster_as_v2': True}
    untouched_env, _, _, _ = load_font(old_path)
    before = {o.path_id: o.get_raw_data() for o in untouched_env.objects}
    after = {o.path_id: o.get_raw_data() for o in read_env.objects}
    assert set(before) == set(after)
    changed = sorted((pid for pid in before if before[pid] != after[pid]))
    assert changed == [4384], changed
    assert current_atlas.tobytes() == old_atlas.tobytes()
    canvas = Image.new('RGB', (1440, 1050), (246, 244, 239))
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 22)
    title = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Medium.otf'), 30)
    small = ImageFont.truetype(str(FONTS / 'NotoSansCJKsc-Regular.otf'), 20)
    ink, muted = ((27, 32, 43), (79, 84, 95))
    draw.text((35, 25), 'TOKYO ヤマノテ BOYS MAIN DISC · 字距微调 v3', font=title, fill=ink)
    draw.text((35, 78), '春夏秋冬花月山水天地 ｜ 字距从上一版 25 收至 24；保留清晰的轻加粗字形', font=label, fill=muted)
    original = render(baseline_atlas, baseline_font['m_CharacterRects'], SAMPLE)
    old_line = render(old_atlas, old_font['m_CharacterRects'], SAMPLE)
    current_line = render(current_atlas, current_font['m_CharacterRects'], SAMPLE)
    for y, text, image in ((140, '原版 · 步长 22', original), (205, '上一版 v2 · 步长 25', old_line), (270, '本次 v3 · 步长 24', current_line)):
        draw.text((35, y), text, font=label, fill=ink)
        canvas.paste(image, (680, y - 13))
    draw.text((35, 350), '4 倍放大 · 上一版 v2', font=label, fill=ink)
    canvas.paste(old_line.resize((old_line.width * 4, old_line.height * 4), Image.Resampling.NEAREST), (330, 335))
    draw.text((35, 545), '4 倍放大 · 本次 v3', font=label, fill=ink)
    canvas.paste(current_line.resize((current_line.width * 4, current_line.height * 4), Image.Resampling.NEAREST), (330, 530))
    draw.text((35, 740), '连续文字 · 本次 v3（2 倍）', font=label, fill=ink)
    sentence = render(current_atlas, current_font['m_CharacterRects'], SENTENCE)
    canvas.paste(sentence.resize((sentence.width * 2, sentence.height * 2), Image.Resampling.NEAREST), (35, 780))
    draw.text((740, 740), '带原版偏移效果（2 倍）', font=label, fill=ink)
    decorated = render(current_atlas, current_font['m_CharacterRects'], SENTENCE, decorated=True)
    canvas.paste(decorated.resize((decorated.width * 2, decorated.height * 2), Image.Resampling.NEAREST), (740, 780))
    draw.text((35, 915), '字形栅格 23 px、轻加粗 0.125 px 沿用 v2；“夏”字及所有字形像素逐字核验一致。', font=small, fill=muted)
    draw.text((35, 963), '实际字库写入后回读的静态预览，尚未进行游戏运行测试。', font=small, fill=muted)
    output = DURABLE / '字体对比_v3_字距微收_待确认.png'
    assert not output.exists()
    canvas.save(output)
    previous = json.loads((DURABLE / '字体预览v2_回读核验.json').read_text('utf-8'))
    report = {'revision': 'v3', 'preview': str(output), 'sample_assets': str(target), 'sample_assets_sha256': sha(target), 'previous_sample': str(old_path), 'previous_sample_sha256': sha(old_path), 'font': previous['font'], 'font_sha256': previous['font_sha256'], 'raster_size': 23, 'fill_stroke_pixels': 0.125, 'old_fullwidth_advance': 25, 'new_fullwidth_advance': 24, 'extra_advance_pixels_at_font_raster_scale': 2.0, 'connected_punctuation_advance_preserved': sorted(CONNECTED_MARKS), 'only_changed_object_ids_vs_v2': changed, 'raster_bytes_identical_to_v2': True, 'sample_glyphs': glyph_proof, 'database_normal_visible_characters': previous['database_normal_visible_characters'], 'missing_characters': previous['missing_characters'], 'coverage_evidence_reused': 'Font file hash is identical to v2; this revision changes only spacing.', 'all_supplemental_translation_complete': False, 'runtime_tested': False, 'approval_status': 'awaiting_user', 'consumer_followup': previous['consumer_followup']}
    save(DURABLE / '字体预览v3_回读核验.json', report)
    with (DURABLE / '字体确认阶段.md').open('a', encoding='utf-8') as stream:
        stream.write(_ptp_config.value('text_data_d478902a85'))
    log(_ptp_config.value('text_data_e1846a0e97'))
    print(json.dumps({key: value for key, value in report.items() if key != 'sample_glyphs'}, ensure_ascii=False))
if __name__ == '__main__':
    main()
