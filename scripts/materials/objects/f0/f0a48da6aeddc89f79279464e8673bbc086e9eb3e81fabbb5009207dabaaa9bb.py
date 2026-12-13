"""Preview a cavity-preserving 16px hinted raster against the current fonts.

The candidate lives only in memory. This script never writes font resources,
font archives, ISOs, the release patcher, or the delivery folder.
"""
from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
OUTPUT = WORK / 'preview' / 'font16_cavity_candidate_20261205_r2'
RASTER_HELPER = AUDIT / 'preview_font16_hinted_render_20261205_r1.py'
SAMPLE = '—彩雪晴明泉，。！？'
SPEAKER = '和泉'
CELL = 16
DISPLAY_SCALE = 3
GLYPH_ZOOM = 12
sys.path.insert(0, _ptp_config.value('input_0161ae1775'))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageDraw, ImageFont
import build_font_similarity_matrix as matrix

def load_helper():
    spec = importlib.util.spec_from_file_location('font16_preview_helper', RASTER_HELPER)
    if spec is None or spec.loader is None:
        raise ImportError(RASTER_HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HIRES = 16
    return module

def sha_image(image: Image.Image) -> str:
    return hashlib.sha256(image.tobytes()).hexdigest()

def main():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    if len(SAMPLE) != 10:
        raise ValueError(f'Expected ten glyphs, got {len(SAMPLE)}')
    OUTPUT.mkdir(parents=True)
    helper = load_helper()
    label_path = Path(_ptp_config.value('input_1c6d362cf6'))
    label = ImageFont.truetype(str(label_path), 18)
    title = ImageFont.truetype(str(label_path), 28)
    resources = []
    rows = []
    for slot in range(6):
        for variant in (0, 1):
            name = f'textfont{slot}_16_{variant}'
            builder, font_matrix, tree, pages, profile, palette, face, face_path, build_report = helper.prepare_resource(name)
            chars = set(SAMPLE + SPEAKER + '【】')
            glyphs = {}
            current = {}
            candidate = {}
            changed_pixels = 0
            for char in chars:
                glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
                glyphs[char] = glyph
                current[char] = bitmap
                candidate_profile = dict(profile)
                candidate[char] = helper.hinted_cell(char, glyph, candidate_profile, palette, face, coverage_gamma=1.15)
                if candidate[char].size != bitmap.size:
                    raise ValueError(f'Glyph quad size changed: {name}/{char}')
                changed_pixels += sum((a != b for a, b in zip(bitmap.get_flattened_data(), candidate[char].get_flattened_data())))
            advance = sum((float(tree['code'][char]['width']) for char in SAMPLE))
            if advance != 160:
                raise ValueError(f'16px ten-character advance changed: {name}: {advance}')
            tagged = variant == 1
            background = (91, 65, 29) if tagged else (28, 53, 80)
            before = helper.render_line(tree, current, SAMPLE, background, tagged=tagged)
            after = helper.render_line(tree, candidate, SAMPLE, background, tagged=tagged)
            before_big = before.resize((before.width * DISPLAY_SCALE, before.height * DISPLAY_SCALE), Image.Resampling.BILINEAR)
            after_big = after.resize((after.width * DISPLAY_SCALE, after.height * DISPLAY_SCALE), Image.Resampling.BILINEAR)
            snow_before = Image.new('RGBA', (CELL, CELL), background + (255,))
            snow_after = Image.new('RGBA', (CELL, CELL), background + (255,))
            snow_before.alpha_composite(current['雪'], (0, 0))
            snow_after.alpha_composite(candidate['雪'], (0, 0))
            rows.append({'resource': name, 'before': before_big, 'after': after_big, 'snow_before': snow_before.resize((CELL * GLYPH_ZOOM, CELL * GLYPH_ZOOM), Image.Resampling.NEAREST), 'snow_after': snow_after.resize((CELL * GLYPH_ZOOM, CELL * GLYPH_ZOOM), Image.Resampling.NEAREST)})
            resources.append({'resource': name, 'face': str(face_path), 'hinted_face_size_px': face.size, 'sample': SAMPLE, 'sample_character_count': len(SAMPLE), 'native_advance_total_px': advance, 'glyph_quad_dimensions_preserved': True, 'required_sample_pixel_channels_changed': changed_pixels, 'outline_radius_native_px': profile.get('outline_variant_1', 0.0), 'synthetic_bold_candidate': profile.get('bold', 0.0), 'coverage_gamma': 1.15, 'palette': 'actual resource CI4 palette; premultiplied-distance quantization', 'raster': 'hinted 13-14px face in original 16px cell; 16x coverage integration'})
    column_width = 230 * DISPLAY_SCALE
    row_height = 58 * DISPLAY_SCALE
    margin_label = 185
    gap = 20
    header = 125
    sheet = Image.new('RGB', (margin_label + column_width * 2 + gap * 3, header + row_height * len(rows) + 20), '#1d2732')
    draw = ImageDraw.Draw(sheet)
    draw.text((22, 13), '雅恋 PSP · 16px 笔画分离候选预览', font=title, fill='white')
    draw.text((22, 54), f'十字样本：{SAMPLE}\u3000·\u3000步进维持160px；重点检查“雪”的内部空隙', font=label, fill='#d2dbe5')
    draw.text((margin_label + gap, 91), '当前16px字库', font=label, fill='#edf2f8')
    draw.text((margin_label + 2 * gap + column_width, 91), '像素提示候选', font=label, fill='#ffcf83')
    for i, row in enumerate(rows):
        y = header + i * row_height
        slot, _size, variant = map(int, row['resource'].removeprefix('textfont').split('_'))
        draw.text((20, y + 12), f'字库{slot} / 变体{variant}\n16px', font=label, fill='#f2d18c')
        sheet.paste(row['before'], (margin_label + gap, y))
        sheet.paste(row['after'], (margin_label + 2 * gap + column_width, y))
    sheet_path = OUTPUT / '16px_六套字库_当前与笔画分离候选_3x.png'
    sheet.save(sheet_path)
    snow_rows = [r for r in rows if r['resource'].endswith('_16_1')]
    snow_row_height = CELL * GLYPH_ZOOM + 35
    snow = Image.new('RGB', (1280, 125 + snow_row_height * len(snow_rows) + 20), '#1d2732')
    sd = ImageDraw.Draw(snow)
    sd.text((22, 13), '“雪”字的16×16纹理格检查', font=title, fill='white')
    sd.text((22, 55), '每行仍按原16px进字步长；右侧分别放大当前与候选的原始CI4纹理。', font=label, fill='#d2dbe5')
    for col, x in enumerate((205, 470, 760, 1025)):
        if col == 0:
            sd.text((x, 92), '字体', font=label, fill='#f2d18c')
        elif col == 1:
            sd.text((x, 92), '当前雪', font=label, fill='#edf2f8')
        elif col == 2:
            sd.text((x, 92), '候选雪', font=label, fill='#ffcf83')
        else:
            sd.text((x, 92), '空隙对照', font=label, fill='#d2dbe5')
    for i, row in enumerate(snow_rows):
        y = 125 + i * snow_row_height
        slot = row['resource'].split('_')[0].removeprefix('textfont')
        sd.text((22, y + 68), f'字库{slot} / 变体1', font=label, fill='#f2d18c')
        snow.paste(row['snow_before'].convert('RGB'), (205, y))
        snow.paste(row['snow_after'].convert('RGB'), (470, y))
        diff = Image.new('RGB', (CELL * GLYPH_ZOOM, CELL * GLYPH_ZOOM), (20, 26, 34))
        a = row['snow_before'].convert('RGB')
        b = row['snow_after'].convert('RGB')
        aa, bb = (list(a.get_flattened_data()), list(b.get_flattened_data()))
        diff.putdata([(255, 174, 64) if x != z else (36, 45, 56) for x, z in zip(aa, bb)])
        snow.paste(diff, (760, y))
    snow_path = OUTPUT / '16px_雪字内腔_当前候选像素对照.png'
    snow.save(snow_path)
    manifest = {'status': 'PREVIEW_ONLY', 'font_resources': len(resources), 'required_sample_glyphs_per_resource': len(SAMPLE), 'sample': SAMPLE, 'sample_advance_px': 160, 'candidate': 'pixel-hinted 13-14px face, retained original weight and outline, gamma 1.15, 16x coverage integration', 'placement': 'actual readback glyph rectangles and 16px MConsole advances', 'display': '3x bilinear line simulation plus 12x nearest snow-cell inspection; not a game screenshot', 'production_fonts_modified': False, 'font_archives_modified': False, 'iso_or_patcher_modified': False, 'runtime_tested': False, 'outputs': [str(sheet_path), str(snow_path)], 'resources': resources}
    (OUTPUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'status': manifest['status'], 'resources': manifest['font_resources'], 'sample': SAMPLE, 'outputs': manifest['outputs'], 'runtime_tested': False}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
