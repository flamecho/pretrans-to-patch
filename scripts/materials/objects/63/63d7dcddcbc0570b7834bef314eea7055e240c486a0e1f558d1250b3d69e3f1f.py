"""Preview 16px grid-size and edge tuning for the selected PSP fonts.

All candidate glyphs are generated in memory. Only diagnostic PNGs and a
manifest are written; production font resources and patch files are untouched.
"""
from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import importlib.util
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = WORK / 'preview' / 'font16_grid_tune_20261205_r2'
RASTER_HELPER = AUDIT / 'preview_font16_hinted_render_20261205_r1.py'
SAMPLE = '—彩雪晴明泉，。！？'
SPEAKER = '和泉'
CELL = 16
DISPLAY_SCALE = 3
GLYPH_ZOOM = 12
sys.path.insert(0, _ptp_config.value('input_5fa9d7d062'))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageDraw, ImageFont

def load_helper():
    spec = importlib.util.spec_from_file_location('font16_grid_tune_helper', RASTER_HELPER)
    if spec is None or spec.loader is None:
        raise ImportError(RASTER_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def load_face(face_path: Path, size: int):
    return ImageFont.truetype(str(face_path), size, layout_engine=ImageFont.Layout.BASIC)

def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if len(SAMPLE) != 10:
        raise ValueError(f'Expected ten glyphs, got {len(SAMPLE)}')
    OUTPUT.mkdir(parents=True)
    helper = load_helper()
    label_path = Path(_ptp_config.value('input_509945da12'))
    label = ImageFont.truetype(str(label_path), 18)
    title = ImageFont.truetype(str(label_path), 26)
    configs = [{'label': '当前补丁', 'face_px': None, 'hires': None, 'gamma': 1.0}, {'label': '14px 提示·基准', 'face_px': 14, 'hires': 4, 'gamma': 1.0}, {'label': '15px 提示·原笔重', 'face_px': 15, 'hires': 4, 'gamma': 1.0}, {'label': '15px 提示·边缘增强', 'face_px': 15, 'hires': 4, 'gamma': 1.25}, {'label': '16px 提示·满格', 'face_px': 16, 'hires': 4, 'gamma': 1.15}]
    manifests = []
    images_by_resource: dict[str, list[dict]] = {}
    for variant in (0, 1):
        name = f'textfont0_16_{variant}'
        builder, font_matrix, tree, pages, profile, palette, base_face, face_path, report = helper.prepare_resource(name)
        glyphs = {}
        current = {}
        for char in set(SAMPLE + SPEAKER + '【】'):
            glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
            glyphs[char] = glyph
            current[char] = bitmap
        background = (91, 65, 29) if variant else (28, 53, 80)
        rows = []
        for config in configs:
            pixels = dict(current)
            face_px = config['face_px']
            if face_px is not None:
                face = load_face(face_path, face_px)
                helper.HIRES = config['hires']
                helper.BASELINE = 13.25 + (face.getmetrics()[0] - base_face.getmetrics()[0])
                changed = 0
                edge_clips = 0
                for char in pixels:
                    bitmap = helper.hinted_cell(char, glyphs[char], profile, palette, face, coverage_gamma=config['gamma'])
                    pixels[char] = bitmap
                    changed += sum((a != b for a, b in zip(current[char].get_flattened_data(), bitmap.get_flattened_data())))
                    rgba = bitmap.convert('RGBA')
                    alpha = rgba.getchannel('A')
                    last_x, last_y = (alpha.width - 1, alpha.height - 1)
                    if alpha.getpixel((0, 0)) or alpha.getpixel((last_x, 0)) or alpha.getpixel((0, last_y)) or alpha.getpixel((last_x, last_y)):
                        edge_clips += 1
                manifests.append({'resource': name, 'candidate': config['label'], 'face_px': face_px, 'integration_scale': config['hires'], 'coverage_gamma': config['gamma'], 'changed_sample_pixel_channels': changed, 'glyphs_touching_quad_corner': edge_clips, 'native_advance_px': sum((float(tree['code'][char]['width']) for char in SAMPLE)), 'glyph_quad_dimensions_preserved': True})
            line = helper.render_line(tree, pixels, SAMPLE, background, tagged=bool(variant))
            line_big = line.resize((line.width * DISPLAY_SCALE, line.height * DISPLAY_SCALE), Image.Resampling.NEAREST)
            snow = Image.new('RGBA', (CELL, CELL), background + (255,))
            snow.alpha_composite(pixels['雪'], (0, 0))
            snow_big = snow.resize((CELL * GLYPH_ZOOM, CELL * GLYPH_ZOOM), Image.Resampling.NEAREST)
            rows.append({'label': config['label'], 'line': line_big, 'snow': snow_big})
        images_by_resource[name] = rows
    row_h = 58 * DISPLAY_SCALE
    line_w = 230 * DISPLAY_SCALE
    snow_w = CELL * GLYPH_ZOOM
    label_w = 190
    gap = 18
    header = 110
    for variant in (0, 1):
        name = f'textfont0_16_{variant}'
        rows = images_by_resource[name]
        sheet = Image.new('RGB', (label_w + gap * 4 + line_w + snow_w, header + row_h * len(rows) + 16), '#1d2732')
        draw = ImageDraw.Draw(sheet)
        draw.text((20, 12), f'雅恋 PSP · 字库0/变体{variant} · 16px 网格清晰度对照', font=title, fill='white')
        draw.text((20, 49), '每个字仍按原16px步进；正文按原生色板逐像素合成，3倍最近邻只用于查看，不做柔化。', font=label, fill='#d2dbe5')
        draw.text((label_w + gap, 78), '正文十字样本 ×3', font=label, fill='#edf2f8')
        draw.text((label_w + gap * 2 + line_w, 78), '“雪”字格 ×12', font=label, fill='#ffcf83')
        for i, row in enumerate(rows):
            y = header + i * row_h
            draw.text((20, y + 16), row['label'], font=label, fill='#f2d18c')
            sheet.paste(row['line'], (label_w + gap, y))
            sheet.paste(row['snow'].convert('RGB'), (label_w + gap * 2 + line_w, y + (row_h - snow_w) // 2))
        out = OUTPUT / f'16px_字库0_变体{variant}_原生像素候选对照.png'
        sheet.save(out)
    manifest = {'status': 'PREVIEW_ONLY', 'resources': ['textfont0_16_0', 'textfont0_16_1'], 'sample': SAMPLE, 'sample_character_count': len(SAMPLE), 'native_advance_px': 160, 'candidate_configs': configs, 'display_method': 'Exact 16px glyph placement and atlas palette compositing; 3x nearest-neighbor visual inspection only.', 'production_fonts_modified': False, 'font_archives_modified': False, 'patch_or_iso_modified': False, 'runtime_tested': False, 'results': manifests}
    (OUTPUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'status': manifest['status'], 'outputs': [str(p) for p in OUTPUT.glob('*.png')], 'runtime_tested': False}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
