from __future__ import annotations
import _ptp_source_config_1756fec972 as _ptp_config
import hashlib
import json
import sqlite3
from pathlib import Path
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import UnityPy
WORK = Path(__file__).resolve().parent
GAME_BUNDLE = WORK / 'update/Data/StreamingAssets/aa/Switch/prefab_assets_all_62cef09ff6766fb58fdb546acc742f85.bundle'
TRANSLATION_DB = Path(_ptp_config.value('input_5553c52506'))
FONT_DIR = Path(_ptp_config.value('input_adfa1ee0ea'))
CANDIDATE = FONT_DIR / 'SourceHanSerifSC-Heavy.otf'
LICENSE = FONT_DIR / 'LICENSE.txt'
OUTPUT_DIR = Path(_ptp_config.value('input_fdbe7621e8'))
STEM = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
PREVIEW = OUTPUT_DIR / f'{STEM}_字体对比预览.png'
REPORT = OUTPUT_DIR / f'{STEM}_字体预览说明.md'
COVERAGE = OUTPUT_DIR / f'{STEM}_字体覆盖检查.json'
PAIRS = [(26716, 27185), (24859, 29233), (35501, 35835), (22818, 26790), (27671, 27668), (38306, 20851), (22793, 21464), (20253, 20256), (39658, 21457), (23019, 23020)]

def native_font_assets():
    env = UnityPy.load(str(GAME_BUNDLE))
    objects = {obj.path_id: obj for obj in env.objects}
    result = {}
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        tree = obj.read_typetree()
        if 'm_CharacterTable' not in tree or 'm_GlyphTable' not in tree:
            continue
        name = tree.get('m_Name', '')
        atlas_ptrs = tree.get('m_AtlasTextures', [])
        if not atlas_ptrs:
            continue
        texture_obj = objects.get(atlas_ptrs[0].get('m_PathID'))
        if texture_obj is None:
            continue
        atlas = texture_obj.read().image
        char_map = {row.get('m_Unicode'): row.get('m_GlyphIndex') for row in tree['m_CharacterTable']}
        glyph_map = {row.get('m_Index'): row for row in tree['m_GlyphTable']}
        result[name] = {'tree': tree, 'atlas': atlas, 'char_map': char_map, 'glyph_map': glyph_map}
    return result

def native_glyph(font_asset, codepoint):
    glyph_id = font_asset['char_map'].get(codepoint)
    glyph = font_asset['glyph_map'].get(glyph_id)
    if glyph is None:
        raise ValueError(f'Native glyph missing: U+{codepoint:04X}')
    rect = glyph['m_GlyphRect']
    x, y = (rect['m_X'], rect['m_Y'])
    w, h = (rect['m_Width'], rect['m_Height'])
    atlas = font_asset['atlas']
    crop = atlas.crop((x, atlas.height - y - h, x + w, atlas.height - y)).getchannel('A')
    crop = crop.point(lambda v: max(0, min(255, int((v - 112) * 255 / 32))))
    return (crop, glyph['m_Metrics'])

def smooth_resize(mask, width, height):
    return mask.resize((max(1, width), max(1, height)), Image.Resampling.LANCZOS)

def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if not CANDIDATE.is_file() or not LICENSE.is_file():
        raise FileNotFoundError('Candidate font or bundled OFL license is missing')
    native = native_font_assets()
    expected_faces = ['BO-RyuminPr6N-ExBold SDF', 'BO-TBMinStd-ExBold SDF']
    if any((name not in native for name in expected_faces)):
        raise ValueError(f'Expected game font assets were not found: {list(native)}')
    candidate = TTFont(CANDIDATE, lazy=False)
    cmap = candidate.getBestCmap() or {}
    db = sqlite3.connect(f'file:{TRANSLATION_DB.as_posix()}?mode=ro', uri=True)
    translated_chars = set()
    source_chars = set()
    target_rows = 0
    for source, machine in db.execute('SELECT source,machineTrans FROM artificialtrans'):
        source_chars.update(source)
        translated = json.loads(machine).get('rengong', '')
        translated_chars.update(translated)
        target_rows += 1
    db.close()
    target_required = {ch for ch in translated_chars if not ch.isspace()}
    missing = sorted((ch for ch in target_required if ord(ch) not in cmap))
    pair_checks = []
    for source_cp, target_cp in PAIRS:
        pair_checks.append({'source': f'U+{source_cp:04X}', 'target': f'U+{target_cp:04X}', 'source_native_faces': {name: source_cp in font_asset['char_map'] for name, font_asset in native.items()}, 'target_candidate_present': target_cp in cmap})
    if not all((all(check['source_native_faces'].values()) and check['target_candidate_present'] for check in pair_checks)):
        raise ValueError('A preview pair is absent from a native face or candidate font')
    scale = 2
    cell_w, cell_h = (286, 112)
    left_w, header_h = (210, 152)
    gutter = 14
    face_w = 288
    width = left_w + 3 * face_w + 4 * gutter
    height = header_h + len(PAIRS) * cell_h + 20
    bg = (31, 37, 48, 255)
    card = (44, 51, 64, 255)
    muted = (183, 194, 210, 255)
    white = (247, 248, 250, 255)
    gold = (247, 199, 107, 255)
    canvas = Image.new('RGBA', (width, height), bg)
    draw = ImageDraw.Draw(canvas)
    system_label = ImageFont.truetype(_ptp_config.value('input_8fd53503ff'), 19)
    system_small = ImageFont.truetype(_ptp_config.value('input_8fd53503ff'), 15)
    candidate_preview = ImageFont.truetype(str(CANDIDATE), 66)
    pair_preview = ImageFont.truetype(str(CANDIDATE), 54)
    candidate_label = ImageFont.truetype(str(FONT_DIR / 'SourceHanSerifSC-Regular.otf'), 21)
    draw.text((gutter, 16), '原游戏 SDF 字形  /  简体中文候选字体', font=system_label, fill=white)
    draw.text((gutter, 48), '源字直接取自游戏 TMP 字库图集；放大仅供检查', font=system_small, fill=muted)
    headers = [(left_w + gutter, 'BO-RyuminPr6N-ExBold SDF', '38 pt · 8,421 字形'), (left_w + 2 * gutter + face_w, 'BO-TBMinStd-ExBold SDF', '40 pt · 7,160 字形'), (left_w + 3 * gutter + 2 * face_w, 'Source Han Serif SC Heavy', '900 · OTF 2.003R · 40 pt')]
    for x, title, subtitle in headers:
        draw.rounded_rectangle((x, 88, x + face_w, header_h - 10), radius=12, fill=card)
        draw.text((x + 12, 98), title, font=system_small, fill=white)
        draw.text((x + 12, 123), subtitle, font=system_small, fill=muted)
    draw.text((gutter, 101), '原字 → 简体字', font=system_small, fill=muted)
    baseline_offset = 90
    for i, (source_cp, target_cp) in enumerate(PAIRS):
        y = header_h + i * cell_h
        draw.rounded_rectangle((gutter, y, width - gutter, y + cell_h - 7), radius=10, fill=card)
        source_char, target_char = (chr(source_cp), chr(target_cp))
        draw.text((gutter + 15, y + 22), source_char, font=pair_preview, fill=gold)
        draw.text((gutter + 82, y + 34), '→', font=system_label, fill=muted)
        draw.text((gutter + 120, y + 22), target_char, font=pair_preview, fill=gold)
        for col, name in enumerate(expected_faces):
            asset = native[name]
            mask, metrics = native_glyph(asset, source_cp)
            adv = float(metrics['m_HorizontalAdvance'])
            bx = float(metrics['m_HorizontalBearingX'])
            by = float(metrics['m_HorizontalBearingY'])
            gx = left_w + gutter + col * (face_w + gutter)
            draw.text((gx + 4, y + 7), f'U+{source_cp:04X}', font=system_small, fill=muted)
            scaled = smooth_resize(mask, mask.width * scale, mask.height * scale)
            pen_x = gx + face_w / 2 - adv * scale / 2
            pos_x = int(pen_x + bx * scale)
            pos_y = int(y + baseline_offset - by * scale)
            glyph_layer = Image.new('RGBA', scaled.size, white)
            glyph_layer.putalpha(scaled)
            canvas.alpha_composite(glyph_layer, (pos_x, pos_y))
        gx = left_w + gutter + 2 * (face_w + gutter)
        draw.text((gx + 4, y + 7), f'U+{target_cp:04X}', font=system_small, fill=muted)
        target_ink = Image.new('RGBA', (face_w, cell_h - 10), (0, 0, 0, 0))
        ink_draw = ImageDraw.Draw(target_ink)
        ink_draw.text((face_w / 2, baseline_offset), target_char, font=candidate_preview, fill=white, anchor='ms')
        canvas.alpha_composite(target_ink, (gx, y))
    canvas.convert('RGB').save(PREVIEW, optimize=True)
    coverage = {'schema': 'font-preview-coverage-v1', 'candidate': str(CANDIDATE), 'sha256': hashlib.sha256(CANDIDATE.read_bytes()).hexdigest(), 'license': str(LICENSE), 'license_sha256': hashlib.sha256(LICENSE.read_bytes()).hexdigest(), 'font_names': [r.toUnicode() for r in candidate['name'].names if r.nameID in (1, 2, 4, 5, 6)], 'font_cmap_codepoints': len(cmap), 'translation_database_rows': target_rows, 'distinct_translated_nonspace_characters': len(target_required), 'missing_translated_characters': [f'U+{ord(ch):04X}' for ch in missing], 'translated_text_coverage': 1.0 if not target_required else (len(target_required) - len(missing)) / len(target_required), 'sample_pairs': pair_checks, 'native_source_bundle': str(GAME_BUNDLE), 'native_faces': [{'name': name, 'family': native[name]['tree'].get('m_FaceInfo', {}).get('m_FamilyName'), 'style': native[name]['tree'].get('m_FaceInfo', {}).get('m_StyleName'), 'point_size': native[name]['tree'].get('m_FaceInfo', {}).get('m_PointSize'), 'atlas_size': [native[name]['tree'].get('m_AtlasWidth'), native[name]['tree'].get('m_AtlasHeight')], 'atlas_characters': len(native[name]['tree']['m_CharacterTable']), 'outline_width': 0, 'face_dilate': 0} for name in expected_faces], 'preview': str(PREVIEW), 'rendering_note': 'Native glyphs sampled from the original game TMP SDF atlases and reconstructed from the Alpha8 distance field; 2x display enlargement is inspection only. Not an in-game screenshot.'}
    COVERAGE.write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report_text = f"# 《薄桜鬼異聞 ベレジンスキーの魔女》字体预览\n\n候选：Source Han Serif SC Heavy 900（OTF 2.003R），文件已在 `{CANDIDATE}{_ptp_config.value('text_data_3e942704b0')}{TRANSLATION_DB}` 中现有 28,526 条译文涉及 {len(target_required):,} 个不同非空白字符；候选字体 cmap 缺字 {len(missing)} 个，已译文本覆盖率 {coverage['translated_text_coverage']:.1%}。这项结果只覆盖译库现有叙事、选项和辞典字符，不包括尚待盘点的菜单、系统界面和图像文字，也不代表对任意玩家自定义姓名的覆盖保证。\n\n预览图：[查看字体对比](<{PREVIEW}>)\n\n覆盖检查：[JSON](<{COVERAGE}>)\n"
    REPORT.write_text(report_text, encoding='utf-8')
    print(json.dumps({'preview': str(PREVIEW), 'report': str(REPORT), 'coverage': str(COVERAGE), 'missing_chars': len(missing), 'distinct_translated_chars': len(target_required), 'preview_pairs': len(PAIRS)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
