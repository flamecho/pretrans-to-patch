"""Compare the tested patch fonts with a higher-precision area raster preview.

This writes preview images and a manifest only. It does not modify font assets,
archives, the ISO, translations, or the patch builder output.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import json
import sys
import unicodedata
from pathlib import Path
DEPENDENCIES = Path(_ptp_config.value('input_62fbfbb2fd'))
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
FONT_ROOT = WORK / 'production_fonts_20261204_r10'
PREVIEW = WORK / 'preview' / 'font_rasterization_20261205_r7'
RASTER_FACTOR = 24
SAMPLE = '一彩雪晴明泉，。！？'
SLOTS = range(6)
SIZES = (8, 16, 24)
VARIANTS = (0, 1)
ZOOM = {8: 6, 16: 4, 24: 3}
BACKGROUND = (68, 77, 89, 255)
FOREGROUND_LABEL = (238, 242, 247)
ACCENT = (255, 205, 119)
sys.path.insert(0, str(DEPENDENCIES))
sys.path.insert(0, str(AUDIT))
from PIL import Image, ImageDraw, ImageFont
import build_production_fonts_20261204 as production
import build_shadow_edge_preview_20261204 as edge
import repair_final_font_cells_20261204_r11 as raster_driver

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def prepare_context(name: str):
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    builder = production.configure_builder(name)
    matrix = builder.selected_preview.matrix
    matrix.SCALE = RASTER_FACTOR
    matrix.SAMPLE_SIZE = size
    resource_root = FONT_ROOT / name
    readback = resource_root / 'readback'
    tree = read_json(readback / f'{name}.json')
    pages = matrix.read_font(readback, name)[1]
    report = read_json(resource_root / 'resource_build_report.json')
    profile = report['profile']
    if size == 24 and slot == 3:
        profile = dict(profile)
        profile['em_by_size'] = float(profile['em_by_size']) * 0.98
    matrix.BASELINE = float(report['baseline_from_cell_top']) / size
    resx = read_json(readback / f'{name}.resx.json')
    palette_path = readback / resx['Resources'][tree['source'][0]['pixel'].rsplit('#', 1)[1]]
    palette = builder.native_palette(palette_path)
    original16_path = WORK / 'plain' / 'font_psb' / f'textfont{slot}_16_{variant}.json'
    original16 = read_json(original16_path)['code']
    face_path = matrix.FACES[profile['face']]
    return (builder, matrix, tree, pages, profile, palette, original16, report, face_path)

def render_candidate(name: str, char: str, context):
    builder, matrix, tree, pages, profile, palette, original16, report, face_path = context
    slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
    current_glyph, current_bitmap = matrix.extract_glyph(tree, pages, char)
    is_fullwidth_punctuation = char == '—' or (ord(char) >= 128 and unicodedata.category(char)[0] in 'PS' and (char in original16) and (abs(float(original16[char]['width']) - 16) < 1e-06))
    if is_fullwidth_punctuation:
        advance = float(size)
    elif size == 16 and char in original16:
        advance = float(original16[char]['width'])
    else:
        advance = float(current_glyph['width'])
    bitmap, metrics, evidence = raster_driver.raster(char, size, advance, profile, variant, matrix, palette)
    candidate = edge.quantize(bitmap, palette).convert('RGBA')
    if float(current_glyph['width']) != float(metrics['width']):
        raise ValueError(f'Candidate changed advance: {name}/{char}')
    if int(current_glyph['w']) != int(metrics['w']):
        raise ValueError(f'Candidate changed native cell width: {name}/{char}')
    if int(current_glyph['height']) != int(metrics['height']):
        raise ValueError(f'Candidate changed nominal font height: {name}/{char}')
    candidate_record = {key: metrics[key] for key in ('a', 'b', 'd', 'w', 'h', 'width', 'height')}
    evidence = dict(evidence)
    evidence['native_advance_preserved'] = True
    evidence['native_cell_width_preserved'] = True
    evidence['nominal_font_height_preserved'] = True
    evidence['candidate_native_storage_dimensions'] = list(candidate.size)
    return (current_glyph, current_bitmap, candidate, candidate_record, evidence, report, face_path)

def make_strip(items: list[tuple[str, Image.Image, dict]], size: int, baseline: float):
    pad = max(2, size // 4)
    placements = []
    pen = 0.0
    min_y = 0.0
    max_y = float(size)
    for char, bitmap, metrics in items:
        y = baseline - float(metrics['a'])
        placements.append((pen, y, bitmap, metrics))
        min_y = min(min_y, y)
        max_y = max(max_y, y + bitmap.height)
        pen += float(metrics['width'])
    y_offset = pad - min_y
    width = max(1, round(pen))
    height = max(size, round(max_y - min_y)) + pad * 2
    canvas = Image.new('RGBA', (width + pad * 2, height), (0, 0, 0, 0))
    for x, y, bitmap, _metrics in placements:
        canvas.alpha_composite(bitmap, (round(pad + x), round(y_offset + y)))
    return canvas

def aligned_pixel_difference(current_bitmap, current_metrics, candidate_bitmap, candidate_metrics):
    current_y = -int(current_metrics['a'])
    candidate_y = -int(candidate_metrics['a'])
    top = min(current_y, candidate_y)
    bottom = max(current_y + current_bitmap.height, candidate_y + candidate_bitmap.height)
    width = max(current_bitmap.width, candidate_bitmap.width)
    height = bottom - top
    current_aligned = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    candidate_aligned = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    current_aligned.alpha_composite(current_bitmap, (0, current_y - top))
    candidate_aligned.alpha_composite(candidate_bitmap, (0, candidate_y - top))
    changed = sum((left != right for left, right in zip(current_aligned.get_flattened_data(), candidate_aligned.get_flattened_data())))
    return (current_aligned, candidate_aligned, changed)

def draw_page(size: int, records: list[dict], title_font, label_font) -> Path:
    zoom = ZOOM[size]
    width = 1880
    row_height = max((max((record[key].height for key in ('current', 'candidate'))) * (zoom + 1) + 42 for record in records))
    header = 125
    height = header + len(records) * row_height + 30
    page = Image.new('RGB', (width, height), (31, 39, 50))
    draw = ImageDraw.Draw(page)
    draw.text((24, 16), f'雅恋 FD PSP · {size}px 字库栅格对照', font=title_font, fill=FOREGROUND_LABEL)
    draw.text((24, 56), f'十字样本：{SAMPLE}\u3000·\u3000当前补丁 vs 候选 {RASTER_FACTOR}×面积采样\u3000·\u3000放大 {zoom}× 最近邻', font=label_font, fill=(205, 216, 229))
    draw.text((24, 86), '字形来自补丁字体读回；候选沿用原笔重、字距、基线、描边和真实CI4调色板。静态预览。', font=label_font, fill=(177, 192, 208))
    draw.text((280, 98), '当前补丁字库', font=label_font, fill=FOREGROUND_LABEL)
    draw.text((1010, 98), '候选重栅格', font=label_font, fill=ACCENT)
    for row, item in enumerate(records):
        y = header + row * row_height
        draw.line((20, y, width - 20, y), fill=(74, 87, 103), width=1)
        draw.text((24, y + 8), f"字库{item['slot']}\n变体{item['variant']}", font=label_font, fill=ACCENT, spacing=4)
        for x, key in ((280, 'current'), (1010, 'candidate')):
            native = item[key]
            panel_width = native.width * zoom
            native_panel = Image.new('RGBA', (native.width, native.height), BACKGROUND)
            native_panel.alpha_composite(native)
            zoomed = native_panel.resize((panel_width, native.height * zoom), Image.Resampling.NEAREST)
            page.paste(native_panel.convert('RGB'), (x, y + 10))
            page.paste(zoomed.convert('RGB'), (x, y + 16 + native.height))
    output = PREVIEW / f'{size}px_当前与候选重栅格.png'
    page.save(output)
    return output

def main() -> None:
    if len(SAMPLE) != 10:
        raise ValueError(f'Expected ten sample characters, got {len(SAMPLE)}')
    PREVIEW.mkdir(parents=True, exist_ok=False)
    label_path = Path(_ptp_config.value('input_3c39d07562'))
    title_font = ImageFont.truetype(str(label_path), 30)
    label_font = ImageFont.truetype(str(label_path), 18)
    pages = []
    manifest = {'status': 'PREVIEW_ONLY', 'baseline_root': str(FONT_ROOT), 'sample_characters': SAMPLE, 'sample_character_count': len(SAMPLE), 'raster_factor': RASTER_FACTOR, 'downsample_filter': 'BOX area averaging', 'quantization': 'actual palette from each read-back font resource', 'metrics_policy': 'preserve native advance, cell width, nominal font height, weight, outline, shift, and common-baseline rule; let bitmap height/bearing follow rasterized edge coverage; one shared 2% em fit for slot 3 at 24px keeps complete ink inside native cells', 'runtime_tested': False, 'preview_pages': [], 'resources': []}
    for size in SIZES:
        records = []
        for slot in SLOTS:
            for variant in VARIANTS:
                name = f'textfont{slot}_{size}_{variant}'
                root = FONT_ROOT / name
                readback = root / 'readback'
                context = prepare_context(name)
                _builder, matrix, tree, pages_by_id, _profile, _palette, _original16, report, face_path = context
                baseline = float(report['baseline_from_cell_top'])
                current_items = []
                candidate_items = []
                candidates = []
                for char in SAMPLE:
                    if char not in tree['code']:
                        raise ValueError(f'Missing sample glyph {name}/{char}')
                    glyph, bitmap = matrix.extract_glyph(tree, pages_by_id, char)
                    current_items.append((char, bitmap, glyph))
                    current, current_bitmap, candidate, candidate_record, evidence, _report, _face_path = render_candidate(name, char, context)
                    if float(current['width']) != float(candidate_record['width']):
                        raise ValueError(f'Candidate changed advance: {name}/{char}')
                    if int(current['w']) != int(candidate_record['w']):
                        raise ValueError(f'Candidate changed native cell width: {name}/{char}')
                    if int(current['height']) != int(candidate_record['height']):
                        raise ValueError(f'Candidate changed nominal font height: {name}/{char}')
                    current_metrics = {key: current[key] for key in ('a', 'b', 'd', 'w', 'h', 'width', 'height')}
                    current_aligned, candidate_aligned, changed_pixels = aligned_pixel_difference(current_bitmap, current_metrics, candidate, candidate_record)
                    candidate_items.append((char, candidate, candidate_record))
                    candidates.append({'character': char, 'current_metrics': current_metrics, 'candidate_raster_metrics': candidate_record, 'current_bitmap_sha256': sha256(current_bitmap.tobytes()), 'candidate_record_sha256': sha256(candidate.tobytes()), 'baseline_aligned_pixel_hashes': {'current': sha256(current_aligned.tobytes()), 'candidate': sha256(candidate_aligned.tobytes())}, 'current_and_candidate_storage_dimensions': {'current': list(current_bitmap.size), 'candidate': list(candidate.size)}, 'baseline_aligned_changed_pixels': changed_pixels, 'evidence': evidence})
                current_strip = make_strip(current_items, size, baseline)
                candidate_strip = make_strip(candidate_items, size, baseline)
                records.append({'slot': slot, 'variant': variant, 'current': current_strip, 'candidate': candidate_strip})
                manifest['resources'].append({'resource': name, 'current_psb_sha256': report['compiled_psb_sha256'], 'source_font_sha256': sha256(face_path.read_bytes()), 'candidate_sample_count': len(candidates), 'samples': candidates})
        output = draw_page(size, records, title_font, label_font)
        manifest['preview_pages'].append({'path': str(output), 'sha256': sha256(output.read_bytes()), 'bytes': output.stat().st_size})
    manifest_path = PREVIEW / 'preview_manifest.json'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': manifest['status'], 'characters': len(SAMPLE), 'resources': len(manifest['resources']), 'pages': manifest['preview_pages']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
