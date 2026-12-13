"""Render ten-glyph 16px previews using a one-pixel-larger hinted face.

This is an isolated visual candidate: resources are read from the current
archive and candidate glyphs remain in memory. No production files are edited.
"""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import importlib.util
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = WORK / 'preview' / 'font16_plus_one_grid_20261205_r1'
RASTER_HELPER = AUDIT / 'preview_font16_hinted_render_20261205_r1.py'
SAMPLE = '—彩雪晴明泉，。！？'
SPEAKER = '和泉'
CELL = 16
DISPLAY_SCALE = 3
GLYPH_ZOOM = 12
COVERAGE_GAMMA = 1.25
INTEGRATION_SCALE = 4
sys.path.insert(0, _ptp_config.value('input_add6bba147'))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageDraw, ImageFont

def load_helper():
    spec = importlib.util.spec_from_file_location('font16_plus_one_helper', RASTER_HELPER)
    if spec is None or spec.loader is None:
        raise ImportError(RASTER_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if len(SAMPLE) != 10:
        raise ValueError(f'Expected ten glyphs, got {len(SAMPLE)}')
    OUTPUT.mkdir(parents=True)
    helper = load_helper()
    label_path = Path(_ptp_config.value('input_002f9c59eb'))
    label = ImageFont.truetype(str(label_path), 18)
    title = ImageFont.truetype(str(label_path), 26)
    resources = []
    preview_rows: dict[int, list[dict]] = {0: [], 1: []}
    for slot in range(6):
        for variant in (0, 1):
            name = f'textfont{slot}_16_{variant}'
            builder, font_matrix, tree, pages, profile, palette, base_face, face_path, build_report = helper.prepare_resource(name)
            chars = set(SAMPLE + SPEAKER + '【】')
            glyphs = {}
            current = {}
            for char in chars:
                glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
                glyphs[char] = glyph
                current[char] = bitmap
            target_size = base_face.size + 1
            target_face = ImageFont.truetype(str(face_path), target_size, layout_engine=ImageFont.Layout.BASIC)
            helper.HIRES = INTEGRATION_SCALE
            helper.BASELINE = 13.25 + (target_face.getmetrics()[0] - base_face.getmetrics()[0])
            candidate = {}
            changed = 0
            edge_touch = []
            for char in chars:
                bitmap = helper.hinted_cell(char, glyphs[char], profile, palette, target_face, coverage_gamma=COVERAGE_GAMMA)
                if bitmap.size != current[char].size:
                    raise ValueError(f'Glyph quad dimensions changed: {name}/{char}')
                candidate[char] = bitmap
                changed += sum((a != b for a, b in zip(current[char].get_flattened_data(), bitmap.get_flattened_data())))
                alpha = bitmap.getchannel('A')
                if alpha.getbbox() and (alpha.getpixel((0, 0)) or alpha.getpixel((alpha.width - 1, 0)) or alpha.getpixel((0, alpha.height - 1)) or alpha.getpixel((alpha.width - 1, alpha.height - 1))):
                    edge_touch.append(char)
            advance = sum((float(tree['code'][char]['width']) for char in SAMPLE))
            if advance != 160:
                raise ValueError(f'16px sample advance changed in render metadata: {name}: {advance}')
            background = (91, 65, 29) if variant else (28, 53, 80)
            before = helper.render_line(tree, current, SAMPLE, background, tagged=bool(variant))
            after = helper.render_line(tree, candidate, SAMPLE, background, tagged=bool(variant))
            before = before.resize((before.width * DISPLAY_SCALE, before.height * DISPLAY_SCALE), Image.Resampling.NEAREST)
            after = after.resize((after.width * DISPLAY_SCALE, after.height * DISPLAY_SCALE), Image.Resampling.NEAREST)
            snow_before = Image.new('RGBA', (CELL, CELL), background + (255,))
            snow_after = Image.new('RGBA', (CELL, CELL), background + (255,))
            snow_before.alpha_composite(current['雪'], (0, 0))
            snow_after.alpha_composite(candidate['雪'], (0, 0))
            snow_before = snow_before.resize((CELL * GLYPH_ZOOM, CELL * GLYPH_ZOOM), Image.Resampling.NEAREST)
            snow_after = snow_after.resize((CELL * GLYPH_ZOOM, CELL * GLYPH_ZOOM), Image.Resampling.NEAREST)
            preview_rows[slot // 3].append({'name': name, 'before': before, 'after': after, 'snow_before': snow_before, 'snow_after': snow_after})
            resources.append({'resource': name, 'face': str(face_path), 'current_hinted_face_px': base_face.size, 'candidate_hinted_face_px': target_size, 'coverage_gamma': COVERAGE_GAMMA, 'integration_scale': INTEGRATION_SCALE, 'sample': SAMPLE, 'sample_character_count': len(SAMPLE), 'native_advance_px': advance, 'glyph_quad_dimensions_preserved': True, 'changed_sample_pixel_channels': changed, 'sample_glyphs_touching_quad_corners': edge_touch})
    line_w = 230 * DISPLAY_SCALE
    snow_w = CELL * GLYPH_ZOOM
    label_w = 180
    gap = 18
    header = 112
    row_h = 58 * DISPLAY_SCALE
    outputs = []
    for group, rows in preview_rows.items():
        sheet = Image.new('RGB', (label_w + gap * 5 + line_w * 2 + snow_w * 2, header + row_h * len(rows) + 18), '#1d2732')
        draw = ImageDraw.Draw(sheet)
        draw.text((20, 12), f'雅恋 PSP · 16px 字库{group * 3}–{group * 3 + 2} 十字样本', font=title, fill='white')
        draw.text((20, 49), '左/右：当前补丁与加1px提示栅格候选；实际16px步进和字库色板，3倍最近邻放大。', font=label, fill='#d2dbe5')
        draw.text((label_w + gap, 78), '当前16px纹理 ×3', font=label, fill='#edf2f8')
        draw.text((label_w + gap * 2 + line_w, 78), '候选：字面+1px ×3', font=label, fill='#ffcf83')
        draw.text((label_w + gap * 3 + line_w * 2, 78), '雪·当前', font=label, fill='#edf2f8')
        draw.text((label_w + gap * 4 + line_w * 2 + snow_w, 78), '雪·候选', font=label, fill='#ffcf83')
        for i, row in enumerate(rows):
            y = header + i * row_h
            slot = int(row['name'].split('_')[0].removeprefix('textfont'))
            variant = int(row['name'].rsplit('_', 1)[1])
            draw.text((18, y + 12), f'字库{slot}\n变体{variant}', font=label, fill='#f2d18c')
            x1 = label_w + gap
            x2 = x1 + line_w + gap
            x3 = x2 + line_w + gap
            x4 = x3 + snow_w + gap
            sheet.paste(row['before'], (x1, y))
            sheet.paste(row['after'], (x2, y))
            sheet.paste(row['snow_before'].convert('RGB'), (x3, y + (row_h - snow_w) // 2))
            sheet.paste(row['snow_after'].convert('RGB'), (x4, y + (row_h - snow_w) // 2))
        out = OUTPUT / f'16px_字库{group * 3}至{group * 3 + 2}_当前与加1px候选.png'
        sheet.save(out)
        outputs.append(str(out))
    manifest = {'status': 'PREVIEW_ONLY', 'font_resources': len(resources), 'required_sample_glyphs_per_resource': len(SAMPLE), 'sample': SAMPLE, 'sample_advance_px': 160, 'candidate': 'selected face at current hinted size +1px; 4x coverage integration; gamma 1.25', 'placement': 'stored MConsole glyph rectangles and native 16px advances', 'display': 'actual resource palette and exact pixel placement, shown at 3x nearest-neighbor; not a game screenshot', 'production_fonts_modified': False, 'font_archives_modified': False, 'patch_or_iso_modified': False, 'runtime_tested': False, 'outputs': outputs, 'resources': resources}
    (OUTPUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'status': manifest['status'], 'resources': len(resources), 'outputs': outputs, 'runtime_tested': False}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
