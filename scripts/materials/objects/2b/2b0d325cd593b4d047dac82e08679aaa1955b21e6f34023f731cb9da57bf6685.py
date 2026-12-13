from __future__ import annotations
import _ptp_source_config_50b437fb59 as _ptp_config
import json
import math
import sys
from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(_ptp_config.value('input_a9b724e6e2'))
REPORTS = ROOT / 'reports'
RELEASE_REPORT = REPORTS / 'complete_release_2026-12-04_v0.3.6.json'
WRAP_REPORT = REPORTS / 'soft_wrap_audit_2026-12-04_v0.3.6.json'
LANGUAGE_STYLE_REPORT = REPORTS / 'font_spacing_language_styles_2026-12-02.json'
TTF = REPORTS / 'font_research_2026-12-03_v3' / 'official_sources' / 'NotoSansSC-VF.ttf'
OUTPUT_DIR = REPORTS / 'ten_glyph_spacing_2026-12-04_v0.3.6'
FONT_BUNDLE = 'f9d31e422018fd73a8aeb2371a5e6b07.bundle'
FONT_PATH_ID = 1819872639284577998
TEXT_COMPONENT_PATH_ID = 8484750719386245305
SAMPLE = '我的命运也许会被改变'
PREVIEW_SCALE = 3
GLYPH_GEOMETRY_PREVIEW = 1.16

def json_read(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def variation_font(size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(TTF), size=size)
    axes = font.get_variation_axes()
    values = [axis['default'] for axis in axes]
    for index, axis in enumerate(axes):
        axis_name = axis.get('name', '')
        if isinstance(axis_name, bytes):
            axis_name = axis_name.decode('ascii', errors='ignore')
        if 'weight' in axis_name.lower() or axis.get('tag') == 'wght':
            values[index] = 400
    font.set_variation_by_axes(values)
    return font

def metric_map(tree: dict) -> dict[int, dict]:
    glyphs = {int(row['m_Index']): row for row in tree['m_GlyphTable']}
    result = {}
    for character in tree['m_CharacterTable']:
        cp = int(character['m_Unicode'])
        glyph = glyphs.get(int(character['m_GlyphIndex']))
        if glyph is None:
            continue
        result[cp] = {'glyph_index': int(glyph['m_Index']), 'advance': float(glyph['m_Metrics']['m_HorizontalAdvance']), 'width': float(glyph['m_Metrics']['m_Width']), 'bearing_x': float(glyph['m_Metrics']['m_HorizontalBearingX']), 'bearing_y': float(glyph['m_Metrics']['m_HorizontalBearingY']), 'glyph_rect': glyph.get('m_GlyphRect')}
    return result

def load_game_font(payload_root: Path) -> tuple[dict, dict]:
    bundle = payload_root / 'romfs/Data/StreamingAssets/aa/Switch' / FONT_BUNDLE
    env = UnityPy.load(bundle.read_bytes())
    fonts = [obj for obj in env.objects if obj.path_id == FONT_PATH_ID]
    if len(fonts) != 1:
        raise RuntimeError(f'Expected one dialogue font {FONT_PATH_ID}, found {len(fonts)}')
    tree = fonts[0].read_typetree()
    return (tree, metric_map(tree))

def lookup_dialogue_styles() -> tuple[dict, dict]:
    report = json_read(LANGUAGE_STYLE_REPORT)
    rows = [item for item in report if item['bundle'].startswith('f9d31e') and int(item['path_id']) == TEXT_COMPONENT_PATH_ID]
    if len(rows) != 1:
        raise RuntimeError(f'Expected one audited dialogue style record, found {len(rows)}')
    styles = {int(style['lang']): style for style in rows[0]['styles']}
    if set(styles) != {0, 1}:
        raise RuntimeError(f'Unexpected language styles: {sorted(styles)}')
    return (styles[0], styles[1])

def calculate_row(text: str, style: dict, face: dict, metrics: dict[int, dict], geometry_scale: float) -> dict:
    face_info = face['m_FaceInfo']
    point_size = float(face_info['m_PointSize'])
    face_scale = float(face_info['m_Scale'])
    font_size = float(style['fontSize'])
    horizontal_scale = font_size / point_size * face_scale * float(style['scale']['x'])
    tracking = float(style['characterSpacing'])
    pen = 0.0
    chars = []
    for char in text:
        cp = ord(char)
        metric = metrics.get(cp)
        if metric is None:
            raise RuntimeError(f'Missing glyph U+{cp:04X} ({char})')
        advance = metric['advance'] * horizontal_scale
        chars.append({'character': char, 'codepoint': f'U+{cp:04X}', 'glyph_index': metric['glyph_index'], 'advance_em_units': metric['advance'], 'advance_ui_units': advance, 'layout_origin_ui_units': pen, 'geometry_width_ui_units': metric['width'] * horizontal_scale * geometry_scale, 'geometry_bearing_x_ui_units': metric['bearing_x'] * horizontal_scale * geometry_scale, 'geometry_bearing_y_ui_units': metric['bearing_y'] * horizontal_scale * geometry_scale})
        pen += advance + tracking
    total_span = pen - tracking if chars else 0.0
    for index, row in enumerate(chars):
        left = row['layout_origin_ui_units'] + row['geometry_bearing_x_ui_units']
        right = left + row['geometry_width_ui_units']
        row['quad_left_ui_units'] = left
        row['quad_right_ui_units'] = right
        if index + 1 < len(chars):
            next_row = chars[index + 1]
            next_left = next_row['layout_origin_ui_units'] + next_row['geometry_bearing_x_ui_units']
            row['quad_gap_to_next_ui_units'] = next_left - right
    return {'language_index': int(style['lang']), 'font_size': font_size, 'character_spacing': tracking, 'point_size': point_size, 'face_scale': face_scale, 'horizontal_scale': horizontal_scale, 'glyph_geometry_scale': geometry_scale, 'layout_span_ui_units': total_span, 'ten_character_box_fraction': total_span / float(style['width']), 'text_box_width_ui_units': float(style['width']), 'chars': chars}

def draw_row(draw: ImageDraw.ImageDraw, y: int, row: dict, style_name: str, text: str, font_size: float, geometry_scale: float, font_obj: dict, ink_font: ImageFont.FreeTypeFont) -> dict:
    zoom = PREVIEW_SCALE
    baseline = y + int(round(2 * font_obj.size + font_size * zoom * 1.3))
    row_start = 48
    draw.text((row_start, y), style_name, fill='#24334a', font=font_obj)
    draw.text((row_start, y + int(font_obj.size * 1.25)), f"字号={row['font_size']:g}  字距参数={row['character_spacing']:g} UI  |  十字排版宽度={row['layout_span_ui_units']:.1f} UI  |  字形几何={geometry_scale:.2f}×", fill='#58667a', font=font_obj)
    text_y = baseline + int(font_obj.size * 0.85)
    origin = 0.0
    prev_ink_right = None
    ink_gaps = []
    for index, char in enumerate(text):
        x = row_start + origin * zoom
        bbox = ink_font.getbbox(char, anchor='ls')
        left = x + bbox[0]
        right = x + bbox[2]
        draw.line((x, text_y - int(font_size * zoom * 1.15), x, text_y + int(font_size * zoom * 0.15)), fill='#a6b3c5', width=2)
        draw.text((x, text_y), char, fill='#17253b', font=ink_font, anchor='ls')
        if prev_ink_right is not None:
            gap = (left - prev_ink_right) / zoom
            ink_gaps.append(gap)
            dim_y = text_y - int(font_size * zoom * 0.38)
            if left >= prev_ink_right:
                draw.line((prev_ink_right, dim_y, left, dim_y), fill='#c24646', width=3)
                draw.line((prev_ink_right, dim_y - 7, prev_ink_right, dim_y + 7), fill='#c24646', width=2)
                draw.line((left, dim_y - 7, left, dim_y + 7), fill='#c24646', width=2)
            else:
                draw.line((left, dim_y, prev_ink_right, dim_y), fill='#c24646', width=3)
                draw.line((left, dim_y - 7, left, dim_y + 7), fill='#c24646', width=2)
                draw.line((prev_ink_right, dim_y - 7, prev_ink_right, dim_y + 7), fill='#c24646', width=2)
        prev_ink_right = right
        origin += row['chars'][index]['advance_ui_units'] + row['character_spacing']
    if text:
        last_origin = row['chars'][-1]['layout_origin_ui_units']
        last_advance = row['chars'][-1]['advance_ui_units']
        layout_end = row_start + (last_origin + last_advance) * zoom
        draw.line((row_start, text_y + 8, layout_end, text_y + 8), fill='#3372a1', width=2)
        draw.line((row_start, text_y + 1, row_start, text_y + 15), fill='#3372a1', width=2)
        draw.line((layout_end, text_y + 1, layout_end, text_y + 15), fill='#3372a1', width=2)
    return {'estimated_ink_gaps_ui_units': ink_gaps, 'mean_estimated_ink_gap_ui_units': sum(ink_gaps) / len(ink_gaps) if ink_gaps else None, 'note': 'Ink bounds are rendered from the bundled Noto Sans SC source font; pen origins and advance/tracking positions come from the current TMP font tables.'}

def main() -> None:
    release = json_read(RELEASE_REPORT)
    payload_root = Path(release['payload_root'])
    tree, metrics = load_game_font(payload_root)
    jp_style, en_style = lookup_dialogue_styles()
    if len(SAMPLE) != 10:
        raise RuntimeError(f'Sample must contain exactly ten characters, got {len(SAMPLE)}')
    rows = {'Language style 0, current glyph geometry': calculate_row(SAMPLE, jp_style, tree, metrics, 1.0), 'Language style 0, illustrative glyph geometry +16%': calculate_row(SAMPLE, jp_style, tree, metrics, GLYPH_GEOMETRY_PREVIEW), 'Language style 1, current glyph geometry': calculate_row(SAMPLE, en_style, tree, metrics, 1.0)}
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    row_height = 300
    width_ui = max((row['layout_span_ui_units'] + 110 for row in rows.values()))
    image = Image.new('RGB', (int(width_ui * PREVIEW_SCALE), row_height * len(rows) + 80), 'white')
    draw = ImageDraw.Draw(image)
    title_font = variation_font(16 * PREVIEW_SCALE)
    normal_font = variation_font(11 * PREVIEW_SCALE)
    draw.text((48, 24), '游戏 TMP 字库计算：十个汉字的排版步进与可见字隙', fill='#17253b', font=title_font)
    row_summaries = {}
    row_names = {'Language style 0, current glyph geometry': '语言样式 0（当前字形）', 'Language style 0, illustrative glyph geometry +16%': '语言样式 0（字形几何放大 16% 示意）', 'Language style 1, current glyph geometry': '语言样式 1（当前字形）'}
    for index, (name, row) in enumerate(rows.items()):
        y = 68 + index * row_height
        if '+16%' in name:
            text_size = int(round(row['font_size'] * GLYPH_GEOMETRY_PREVIEW * PREVIEW_SCALE))
        else:
            text_size = int(round(row['font_size'] * PREVIEW_SCALE))
        ink_font = variation_font(text_size)
        row_summaries[name] = draw_row(draw, y, row, row_names[name], SAMPLE, row['font_size'], row['glyph_geometry_scale'], normal_font, ink_font)
    image_path = OUTPUT_DIR / 'ten_glyph_spacing_v0.3.6_116.png'
    image.save(image_path)
    result = {'date': '2026-12-04', 'baseline_release': 'v0.3.6_20261204', 'runtime_screenshot': False, 'image': str(image_path), 'sample': SAMPLE, 'sample_character_count': len(SAMPLE), 'font_asset': tree.get('m_Name'), 'font_family': tree['m_FaceInfo'].get('m_FamilyName'), 'font_path_id': FONT_PATH_ID, 'font_point_size': float(tree['m_FaceInfo']['m_PointSize']), 'font_face_scale': float(tree['m_FaceInfo']['m_Scale']), 'calculation': 'Per-character TMP advance = glyph horizontalAdvance × fontSize / font point size × face scale; characterSpacing is added between visible glyphs only; total width is ten advances plus nine tracking intervals.', 'rows': rows, 'visual_gap_estimates': row_summaries, 'limitations': ['The figure is a static metric-based preview, not a captured game frame.', 'Character source shapes are rendered from the exact bundled Noto Sans SC variable font at Regular 400; TMP pen positions use glyph records from v0.3.6.', 'The two serialized language styles are shown separately because the active in-game language selection was not observed in a running game.', 'The +16% row is a visual proposal only; its TMP geometry is not written into the installed font or release.']}
    (OUTPUT_DIR / 'ten_glyph_spacing_v0.3.6_116.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'image': str(image_path), 'sample': SAMPLE, 'rows': {name: {'size': row['font_size'], 'tracking': row['character_spacing'], 'span': round(row['layout_span_ui_units'], 3), 'advances': [round(item['advance_ui_units'], 3) for item in row['chars']], 'pen_origins': [round(item['layout_origin_ui_units'], 3) for item in row['chars']]} for name, row in rows.items()}}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
