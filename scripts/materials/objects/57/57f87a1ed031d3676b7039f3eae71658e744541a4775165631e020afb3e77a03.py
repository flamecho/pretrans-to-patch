"""Compare current and hinted 16px font samples through native MConsole placement.

This is a preview-only script. It reads the final r3 font archive, creates a
diagnostic hinted raster in memory, and writes comparison images and a report.
It does not modify production font archives, the ISO, or the delivered patch.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import hashlib
import json
import math
import sys
from pathlib import Path
DEPENDENCIES = Path(_ptp_config.value('input_e9870d5973'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
FONT_ROOT = WORK / 'production_fonts_rasterized_20261205_r3'
OUTPUT = WORK / 'preview' / 'font16_hinted_render_20261205_r4'
SAMPLE = '—彩雪晴明泉，。！？'
SPEAKER = '和泉'
CELL = 16
BASELINE = 13.25
HIRES = 4
DISPLAY_SCALE = 3
sys.path.insert(0, str(DEPENDENCIES))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import build_font_similarity_matrix as matrix
import build_production_fonts_20261204 as production
import build_shadow_edge_preview_20261204 as edge

def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def dilate(mask: Image.Image, radius_px: float) -> Image.Image:
    radius = max(0, round(radius_px * HIRES))
    if radius <= 0:
        return mask
    return mask.filter(ImageFilter.MaxFilter(radius * 2 + 1))

def gamma_mask(mask: Image.Image, gamma: float) -> Image.Image:
    if abs(gamma - 1.0) < 1e-09:
        return mask
    return mask.point(lambda value: round(255 * (value / 255) ** gamma))

def prepare_resource(name: str):
    builder = production.configure_builder(name)
    font_matrix = builder.selected_preview.matrix
    folder = FONT_ROOT / name / 'readback'
    tree, pages = font_matrix.read_font(folder, name)
    report = read(FONT_ROOT / name / 'resource_build_report.json')
    profile = report['profile']
    sidecar = read(folder / f'{name}.resx.json')
    palette_id = tree['source'][0]['pixel'].rsplit('#', 1)[1]
    palette_path = folder / sidecar['Resources'][palette_id]
    palette = builder.native_palette(palette_path)
    face_path = font_matrix.FACES[profile['face']]
    face_px = max(1, round(CELL * float(profile['em_by_size'])))
    face = ImageFont.truetype(str(face_path), face_px, layout_engine=ImageFont.Layout.BASIC)
    return (builder, font_matrix, tree, pages, profile, palette, face, face_path, report)

def hinted_cell(char: str, glyph: dict, profile: dict, palette: list, face: ImageFont.FreeTypeFont, coverage_gamma: float=1.0):
    """Hint the core at 16px, then area-integrate fractional bold/outline edges."""
    padding = 8
    width = CELL + padding * 2
    height = CELL + padding * 2
    high_size = (width * HIRES, height * HIRES)
    source_coverage = Image.new('L', (width, height), 0)
    painter = ImageDraw.Draw(source_coverage)
    advance = float(glyph['width'])
    natural_width = float(face.getlength(char))
    x = padding + (advance - natural_width) / 2
    y = padding + BASELINE
    painter.text((round(x), round(y)), char, font=face, fill=255, anchor='ls')
    high_fill = source_coverage.resize(high_size, Image.Resampling.NEAREST)
    high_fill = dilate(high_fill, float(profile.get('bold', 0.0)) * CELL / 16)
    outline_radius = float(profile.get('outline_variant_1', 0.0)) * CELL / 16
    high_shadow = dilate(high_fill, outline_radius) if outline_radius else high_fill.copy()
    if profile.get('native_variant_masks'):
        dx = round(CELL / 16 * HIRES * float(profile.get('variant_shift_x_ratio', 0.0)))
        dy = round(CELL / 16 * HIRES * float(profile.get('variant_shift_y_ratio', 0.0)))
        shifted = Image.new('L', high_size, 0)
        shifted.paste(high_shadow, (dx, dy))
        shift_alpha = float(profile.get('variant_shift_alpha', 1.0))
        if shift_alpha != 1.0:
            shifted = shifted.point(lambda value: round(value * shift_alpha))
        high_shadow = shifted
    fill = high_fill.resize((width, height), Image.Resampling.BOX)
    shadow = high_shadow.resize((width, height), Image.Resampling.BOX)
    fill_gamma = float(profile.get('preview_fill_gamma', 1.0))
    shadow_gamma = float(profile.get('preview_shadow_gamma', 1.0))
    fill = gamma_mask(fill, fill_gamma * coverage_gamma)
    shadow = gamma_mask(shadow, shadow_gamma * coverage_gamma)
    if profile.get('native_variant_masks'):
        values = []
        for fv, sv in zip(fill.get_flattened_data(), shadow.get_flattened_data()):
            alpha = fv + sv * (1 - fv / 255)
            shade = round(255 * fv / alpha) if alpha else 255
            values.append((shade, shade, shade, round(alpha)))
        rgba = Image.new('RGBA', (width, height))
        rgba.putdata(values)
    else:
        rgba = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        black = Image.new('RGBA', (width, height), (0, 0, 0, 255))
        black.putalpha(shadow)
        rgba = Image.alpha_composite(rgba, black)
        white = Image.new('RGBA', (width, height), (255, 255, 255, 0))
        white.putalpha(fill)
        rgba = Image.alpha_composite(rgba, white)
    indexed = edge.quantize(rgba, palette).convert('RGBA')
    top = padding - int(round(float(glyph['a'])))
    left = padding
    out = indexed.crop((left, top, left + int(glyph['w']), top + int(glyph['h'])))
    if out.size != (int(glyph['w']), int(glyph['h'])):
        raise ValueError(f'Hinted glyph size changed: {char!r} {out.size}')
    if not out.getchannel('A').getbbox():
        raise ValueError(f'Hinted raster is blank: {char!r}')
    return out

def render_line(tree: dict, bitmaps: dict[str, Image.Image], text: str, background: tuple[int, int, int], *, tagged: bool) -> Image.Image:
    canvas = Image.new('RGBA', (230, 58), background + (255,))
    if tagged:
        name = f'【{SPEAKER}】'
        name_x, name_pen = (8, 3)
        for char in name:
            glyph = tree['code'][char]
            canvas.alpha_composite(bitmaps[char], (name_x, name_pen - int(round(float(glyph['a'])))))
            name_x += round(float(glyph['width']))
    else:
        name_x, name_pen = (8, 3)
        for char in SPEAKER:
            glyph = tree['code'][char]
            canvas.alpha_composite(bitmaps[char], (name_x, name_pen - int(round(float(glyph['a'])))))
            name_x += round(float(glyph['width']))
    pen_x, pen_y = (8, 27)
    for char in SAMPLE:
        glyph = tree['code'][char]
        canvas.alpha_composite(bitmaps[char], (pen_x, pen_y - int(round(float(glyph['a'])))))
        pen_x += round(float(glyph['width']))
    if pen_x != 8 + 10 * 16:
        raise ValueError(f'Native sample advance drifted: {pen_x - 8}')
    return canvas.convert('RGB')

def build_preview():
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    OUTPUT.mkdir(parents=True)
    resources = []
    rows = []
    for slot in range(6):
        for variant in (0, 1):
            name = f'textfont{slot}_16_{variant}'
            builder, font_matrix, tree, pages, profile, palette, face, face_path, build_report = prepare_resource(name)
            current = {}
            hinted = {}
            changes = 0
            for char in set(SAMPLE + SPEAKER + '【】'):
                glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
                current[char] = bitmap
                hinted[char] = hinted_cell(char, glyph, profile, palette, face)
                changes += sum((a != b for a, b in zip(bitmap.get_flattened_data(), hinted[char].get_flattened_data())))
            background = (91, 65, 29) if variant else (28, 53, 80)
            tagged = bool(variant)
            before = render_line(tree, current, SAMPLE, background, tagged=tagged)
            after = render_line(tree, hinted, SAMPLE, background, tagged=tagged)
            before_big = before.resize((before.width * DISPLAY_SCALE, before.height * DISPLAY_SCALE), Image.Resampling.BILINEAR)
            after_big = after.resize((after.width * DISPLAY_SCALE, after.height * DISPLAY_SCALE), Image.Resampling.BILINEAR)
            rows.append({'resource': name, 'before': before_big, 'after': after_big, 'background': background})
            resources.append({'resource': name, 'font_face': str(face_path), 'hinted_face_size_px': face.size, 'sample': SAMPLE, 'sample_characters': len(SAMPLE), 'advance_total_px': 10 * CELL, 'current_atlas_pixel_differences_in_sample': changes, 'metrics_policy': 'current glyph advance, atlas rectangle, height, bearing, palette and page texture retained', 'raster_policy': 'FreeType hinted native-size core; 4x subpixel outline and actual CI4 palette quantization', 'display_preview': 'native 16px placement enlarged 3x with bilinear interpolation'})
    label_path = Path(_ptp_config.value('input_41750ffbb0'))
    label = ImageFont.truetype(str(label_path), 20)
    title = ImageFont.truetype(str(label_path), 30)
    col_w, row_h = (230 * DISPLAY_SCALE, 58 * DISPLAY_SCALE)
    left_label = 190
    gap = 22
    header = 125
    sheet = Image.new('RGB', (left_label + col_w * 2 + gap * 3, header + row_h * len(rows) + 20), '#1d2732')
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 14), '雅恋 PSP · 16px 游戏字库离线渲染对照', font=title, fill='white')
    draw.text((24, 58), f'十字样本：{SAMPLE}\u3000·\u3000旧版与候选使用同一16px进字步长', font=label, fill='#d0d9e4')
    draw.text((left_label + gap, 91), '当前补丁16px纹理', font=label, fill='#edf2f8')
    draw.text((left_label + gap + col_w + gap, 91), '16px提示栅格候选', font=label, fill='#ffcf83')
    for i, row in enumerate(rows):
        y = header + i * row_h
        slot, _size, variant = map(int, row['resource'].removeprefix('textfont').split('_'))
        draw.text((24, y + 12), f'字库{slot} / 变体{variant}\n格宽16px', font=label, fill='#f2d18c')
        sheet.paste(row['before'], (left_label + gap, y))
        sheet.paste(row['after'], (left_label + gap * 2 + col_w, y))
    sheet_path = OUTPUT / '16px_六套字库_原补丁与候选_3x显示模拟.png'
    sheet.save(sheet_path)
    detail_rows = [r for r in rows if r['resource'] in ('textfont0_16_0', 'textfont0_16_1')]
    detail = Image.new('RGB', (col_w * 2 + gap * 3, 120 + row_h * 2), '#1d2732')
    dd = ImageDraw.Draw(detail)
    dd.text((24, 14), '默认字库0 · 16px 正文十字样本', font=title, fill='white')
    dd.text((gap, 65), '当前补丁', font=label, fill='#edf2f8')
    dd.text((col_w + gap * 2, 65), '提示栅格候选', font=label, fill='#ffcf83')
    for i, row in enumerate(detail_rows):
        y = 100 + i * row_h
        detail.paste(row['before'], (gap, y))
        detail.paste(row['after'], (col_w + gap * 2, y))
    detail_path = OUTPUT / '16px_字库0_正文与姓名牌_原补丁及候选.png'
    detail.save(detail_path)
    tuning = []
    for name in ('textfont0_16_0', 'textfont0_16_1'):
        builder, font_matrix, tree, pages, profile, palette, face, face_path, build_report = prepare_resource(name)
        current = {}
        glyphs = {}
        for char in set(SAMPLE + SPEAKER + '【】'):
            glyph, bitmap = font_matrix.extract_glyph(tree, pages, char)
            glyphs[char] = glyph
            current[char] = bitmap
        background = (91, 65, 29) if name.endswith('_1') else (28, 53, 80)
        is_tagged = name.endswith('_1')
        variants = [('当前补丁', None, 1.0), ('提示栅格·柔和', 1.0, 0.82), ('提示栅格·中性', 1.0, 1.0), ('提示栅格·清晰', 1.0, 1.22)]
        for label_text, _unused, gamma in variants:
            pixels = dict(current)
            if gamma != 1.0 or label_text != '当前补丁':
                for char in pixels:
                    pixels[char] = hinted_cell(char, glyphs[char], profile, palette, face, gamma)
            rendered = render_line(tree, pixels, SAMPLE, background, tagged=is_tagged)
            enlarged = rendered.resize((rendered.width * DISPLAY_SCALE, rendered.height * DISPLAY_SCALE), Image.Resampling.BILINEAR)
            tuning.append({'resource': name, 'label': label_text, 'gamma': gamma, 'image': enlarged})
    tuning_w = 230 * DISPLAY_SCALE
    tuning_h = 58 * DISPLAY_SCALE
    tuning_gap = 18
    tuning_label_w = 190
    tuning_sheet = Image.new('RGB', (tuning_label_w + tuning_w * 4 + tuning_gap * 5, 130 + tuning_h * 2 + 24), '#1d2732')
    td = ImageDraw.Draw(tuning_sheet)
    td.text((24, 14), '默认字库0 · 16px 边缘采样力度对照', font=title, fill='white')
    td.text((24, 58), '柔和保留更多浅边缘；清晰提高边缘对比。四栏同字、同advance、同底色。', font=label, fill='#d0d9e4')
    for col, label_text in enumerate(('当前补丁', '柔和', '中性', '清晰')):
        td.text((tuning_label_w + tuning_gap + col * (tuning_w + tuning_gap), 96), label_text, font=label, fill='#ffcf83' if col else '#edf2f8')
    for i, name in enumerate(('textfont0_16_0', 'textfont0_16_1')):
        y = 130 + i * tuning_h
        td.text((24, y + 14), '变体0' if i == 0 else '变体1', font=label, fill='#f2d18c')
        subset = [item for item in tuning if item['resource'] == name]
        for col, item in enumerate(subset):
            tuning_sheet.paste(item['image'], (tuning_label_w + tuning_gap + col * (tuning_w + tuning_gap), y))
    tuning_path = OUTPUT / '16px_字库0_边缘柔和度与清晰度四档对照.png'
    tuning_sheet.save(tuning_path)
    manifest = {'status': 'PREVIEW_ONLY', 'fonts_built': len(resources), 'resources': resources, 'sample': SAMPLE, 'sample_characters': len(SAMPLE), 'actual_render_placement': 'stored MConsole glyph rectangle and advance; 16px origin steps; native palette-decoded RGBA', 'candidate_method': 'FreeType hinted core at rounded native 16px face size; 4x fractional profile bold/outline; premultiplied CI4 palette quantization; gamma tuning is preview-only', 'display_method': '3x bilinear scale for image preview only; glyph placement and step remain at native 16px; no game or emulator started', 'geometry_and_advance_preserved': True, 'glyph_quad_dimensions_preserved': True, 'candidate_is_not_compiled_or_packaged': True, 'outputs': [str(sheet_path), str(detail_path), str(tuning_path)], 'production_fonts_modified': False, 'font_archives_modified': False, 'patch_or_iso_modified': False, 'runtime_tested': False}
    (OUTPUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({'status': manifest['status'], 'resources': len(resources), 'sample': SAMPLE, 'outputs': manifest['outputs'], 'runtime_tested': False}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    build_preview()
