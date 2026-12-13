"""Render the 94 speaker nameplates using the approved image lettering style."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from scipy import ndimage
from revision_support import WORK, REPORT, progress, save
from gim_native import GIM
import build_image_samples as samples
import clean_image_text as cleaner
OUT = WORK / 'speaker_nameplates_20261208'
FONT_RELATIVE = 'chill-round-v3.200/ChillRoundFBold.otf'
FONT_PATH = samples.SHARED / FONT_RELATIVE
FONT_SHA256 = '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'
FILL_EXPAND = 0.125
RASTER_SCALE = 8
APPROVED_PRESET = REPORT / '图片文字整体回调预览_v5_20261208/image_lettering_style_v5.json'

def prepare_name_backgrounds():
    """Reuse aligned original pixels, repairing only fully occluded remnants."""
    evidence = []
    for family in ('name_o', 'name_p'):
        background = samples.name_background(family).copy()
        holes = np.zeros(background.shape[:2], dtype=bool)
        if family == 'name_p':
            for x, y in ((50, 15), (58, 15), (50, 16), (58, 16), (50, 17)):
                holes[y, x] = True
            holes = ndimage.binary_dilation(holes, iterations=1)
            background = np.asarray(samples.heal(Image.fromarray(background), holes))
        samples.BACKGROUNDS[family] = background
        target = OUT / 'background_templates' / f'{family}.png'
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(background).save(target)
        Image.fromarray(holes.astype(np.uint8) * 255).save(target.with_stem(family + '_repair_mask'))
        evidence.append({'family': family, 'source_count': len(list((WORK / 'decoded_images/subimage/name').glob(family + '_*.png'))), 'strategy': 'same-coordinate lowest-opacity original donor; bounded residual interpolation', 'interpolated_pixels': int(holes.sum()), 'rgba_sha256': hashlib.sha256(background.tobytes()).hexdigest(), 'template': str(target)})
    return evidence

def clean_nameplate(row, original):
    """Clear the full original lettering width independently of Chinese boxes."""
    values = np.asarray(original.image)
    background = samples.name_background(row['family'])
    allowed = np.zeros(values.shape[:2], dtype=bool)
    if row['family'] == 'name_o':
        allowed[8:30, 2:121] = True
    else:
        allowed[8:26, 5:118] = True
    difference = np.max(np.abs(values.astype(np.int32) - background.astype(np.int32)), axis=2)
    mask = ndimage.binary_dilation((difference > 3) & allowed, iterations=1) & allowed
    clean = values.copy()
    clean[mask] = background[mask]
    assert np.array_equal(clean[~mask], values[~mask])
    assert np.max(np.abs(clean.astype(np.int32) - background.astype(np.int32)), axis=2)[allowed].max() <= 3
    return (Image.fromarray(clean), mask)

def selected_group(source):
    if source.startswith('subimage/name/'):
        return 'nameplate'
    return None

def make_contact_sheets(rows):
    sheet_dir = OUT / 'review_sheets'
    sheet_dir.mkdir(parents=True)
    name_font = ImageFont.truetype(_ptp_config.value('input_cfd0e33bc9'), 12)
    title_font = ImageFont.truetype(_ptp_config.value('input_cfd0e33bc9'), 22)
    by_group = {}
    for row in rows:
        by_group.setdefault(row['group'], []).append(row)
    for group, group_rows in by_group.items():
        per_page = 24 if group == 'nameplate' else 8
        columns = 4 if group == 'nameplate' else 2
        card_w = 330 if group == 'nameplate' else 640
        card_h = 175 if group == 'nameplate' else 210
        for page in range((len(group_rows) + per_page - 1) // per_page):
            subset = group_rows[page * per_page:(page + 1) * per_page]
            sheet = Image.new('RGB', (columns * card_w, 42 + (len(subset) + columns - 1) // columns * card_h), '#59646c')
            draw = ImageDraw.Draw(sheet)
            draw.text((10, 8), f'{group} / {page + 1}    原图与中文实际GIM回读', font=title_font, fill='white')
            for idx, row in enumerate(subset):
                x = idx % columns * card_w
                y = 42 + idx // columns * card_h
                draw.text((x + 4, y + 2), Path(row['source']).name, font=name_font, fill='white')
                original = GIM(WORK / 'original_images' / row['source']).image.convert('RGBA')
                revised = Image.open(row['preview_png']).convert('RGBA')
                if group == 'nameplate':
                    scale = 2
                    for image, yy in [(original, y + 21), (revised, y + 98)]:
                        thumb = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
                        sheet.paste(thumb, (x + 4, yy), thumb)
                else:
                    for image, xx in [(original, x + 4), (revised, x + card_w // 2 + 2)]:
                        max_w, max_h = (card_w // 2 - 10, card_h - 32)
                        factor = min(max_w / image.width, max_h / image.height, 1)
                        width, height = (max(1, round(image.width * factor)), max(1, round(image.height * factor)))
                        thumb = image.resize((width, height), Image.Resampling.NEAREST)
                        sheet.paste(thumb, (xx, y + 20), thumb)
            sheet.save(sheet_dir / f'{group}_{page + 1:02d}.png')

def main():
    assert not OUT.exists(), f'Preserve existing output: {OUT}'
    preset = json.loads(APPROVED_PRESET.read_text(encoding='utf-8'))
    assert preset['version'] == 'v5' and preset['fill_expand_native_px'] == FILL_EXPAND
    assert preset['raster_scale'] == RASTER_SCALE
    assert hashlib.sha256(FONT_PATH.read_bytes()).hexdigest() == FONT_SHA256 == preset['font_sha256']
    catalog_path = WORK / 'text_audit/image_translation_catalog.json'
    catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
    selected = []
    for row in catalog['images']:
        group = selected_group(row['source'])
        if group:
            scoped = json.loads(json.dumps(row, ensure_ascii=False))
            selected.append(dict(scoped, group=group))
    assert len(selected) == 94 and sum((len(row['labels']) for row in selected)) == 94
    assert sum((row['group'] == 'nameplate' for row in selected)) == 94
    missing_glyphs = set()
    needed_chars = set(''.join((label['text'] for row in selected for label in row['labels'])))
    with TTFont(FONT_PATH) as font:
        cmap = font.getBestCmap()
        missing_glyphs = sorted((char for char in needed_chars if cmap.get(ord(char)) in (None, '.notdef')))
    assert not missing_glyphs, missing_glyphs
    OUT.mkdir(parents=True)
    (OUT / 'gim').mkdir()
    (OUT / 'png').mkdir()
    (OUT / 'clean_png').mkdir()
    (OUT / 'clean_masks').mkdir()
    background_evidence = prepare_name_backgrounds()
    checks = []
    for i, row in enumerate(selected, 1):
        relative = Path(row['source'])
        original = GIM(WORK / 'original_images' / relative)
        clean_png, clean_mask = clean_nameplate(row, original)
        assert clean_png.size == original.image.size
        revised = clean_png
        painted = np.zeros(clean_mask.shape, dtype=bool)
        actual_labels = []
        for label in row['labels']:
            revised, glyph_mask = samples.draw_label(revised, label['text'], label['box'], FONT_PATH, label['size'], label['fill'], label['stroke'], label['stroke_width'], FILL_EXPAND, RASTER_SCALE)
            painted |= glyph_mask
            actual_labels.append({'source': label['source'], 'translation': label['text'], 'translation_note': label.get('translation_note', ''), 'box': label['box'], 'nominal_size': label['size'], 'fill': label['fill'], 'outline': label['stroke'], 'outline_width': label['stroke_width'], 'fill_expand_native_px': FILL_EXPAND, 'raster_scale': RASTER_SCALE})
        changed = clean_mask | painted
        payload = original.quantize_changed(revised, changed)
        target = OUT / 'gim' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        decoded = GIM(target)
        assert decoded.image.size == original.image.size
        assert decoded.palette.tobytes() == original.palette.tobytes()
        assert np.array_equal(decoded.indices[~changed], original.indices[~changed]), row['source']
        assert payload[:original.pixel_start] == original.data[:original.pixel_start]
        assert payload[original.pixel_start + original.pixel_size:] == original.data[original.pixel_start + original.pixel_size:]
        assert decoded.encode_indices(decoded.indices) == payload
        png_path = OUT / 'png' / relative.with_suffix('.png')
        png_path.parent.mkdir(parents=True, exist_ok=True)
        decoded.image.save(png_path)
        clean_out = OUT / 'clean_png' / relative.with_suffix('.png')
        clean_out.parent.mkdir(parents=True, exist_ok=True)
        clean_png.save(clean_out)
        mask_out = OUT / 'clean_masks' / relative.with_suffix('.png')
        mask_out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(changed.astype(np.uint8) * 255).save(mask_out)
        checks.append({'source': row['source'], 'group': row['group'], 'clean_strategy': row['clean_strategy'], 'labels': actual_labels, 'clean_mask_pixels': int(clean_mask.sum()), 'glyph_mask_pixels': int(painted.sum()), 'changed_mask_pixels': int(changed.sum()), 'source_gim_sha256': hashlib.sha256(original.data).hexdigest(), 'revised_gim_sha256': hashlib.sha256(payload).hexdigest(), 'preview_png': str(png_path), 'gim_changed': payload != original.data, 'palette_dimensions_header_tail_preserved': True, 'outside_changed_mask_indices_preserved': True, 'gim_readback_roundtrip': True, 'clean_pass_complete_before_typesetting': True})
        if i % 25 == 0:
            print('RENDERED', i, '/', len(selected), flush=True)
            if i % 50 == 0:
                progress(f'说话人名札已嵌入中文并写回GIM：{i}/{len(selected)}；清字覆盖原文全宽，逐项核对调色板、蒙版外像素、尺寸与容器头尾。')
    selected_paths = {row['source'] for row in selected}
    assert len(selected_paths) == 94
    groups = Counter((row['group'] for row in selected))
    assert groups == {'nameplate': 94}
    make_contact_sheets(checks)
    manifest = {'created_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'game': catalog.get('game', 'おもちゃ箱の国のアリス ～ Wonderful Wonder World ～'), 'user_scope': '只重绘94张说话人名札；剧情选项是脚本文字，沿用已翻译的原生剧本记录。本次不改系统、地图、菜单和其他图片。', 'scope_groups': dict(groups), 'image_count': len(checks), 'label_count': sum((len(row['labels']) for row in checks)), 'font': str(FONT_PATH), 'font_sha256': FONT_SHA256, 'approved_style_preset': str(APPROVED_PRESET), 'fill_expand_native_px': FILL_EXPAND, 'raster_scale': RASTER_SCALE, 'glyph_coverage_missing': missing_glyphs, 'background_templates': background_evidence, 'translations': [{'source': item['source'], 'translation': item['text'], 'member': row['source'], 'group': row['group']} for row in selected for item in row['labels']], 'images': checks, 'game_logo_untouched': True, 'replay_and_character_art_untouched': True, 'runtime_tested': False, 'full_patch_built': False}
    save(OUT / 'manifest.json', manifest)
    for name in ('ChillRoundFBold.otf', 'LICENSE.txt'):
        shutil.copyfile(FONT_PATH.parent / name, OUT / name)
    progress(f"用户最新指定图片范围已完成：{len(checks)}{_ptp_config.value('text_data_f6e9aaaa12')}")
    print(OUT)
if __name__ == '__main__':
    main()
