"""Recalibrate every image lettering sample with one lighter fill expansion."""
import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import build_image_samples as samples
from build_image_bolder_preview import native_ink_coverage
from gim_native import GIM
from revision_support import WORK, REPORT, save, progress
OUT = WORK / 'image_balanced_preview_v5'
DURABLE = REPORT / '图片文字整体回调预览_v5_20261208'
PREVIOUS = WORK / 'image_bolder_preview_v4'
INITIAL = WORK / 'uniform_bold_preview_v1/images'
FONT = 'chill-round-v3.200/ChillRoundFBold.otf'
FONT_SHA256 = '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'
FILL_EXPAND = 0.125
ROW_NAMES = ['金色名札 · 短名', '蓝色名札 · 短名', '金色名札 · 长名', '蓝色名札 · 长名', '标题按钮 · 普通／选中', '菜单按钮 · 普通／选中']

def make_all_comparison(rows):
    sheet = Image.new('RGB', (1680, 1510), '#59646c')
    draw = ImageDraw.Draw(sheet)
    title_font = ImageFont.truetype(_ptp_config.value('input_741a1f7473'), 25)
    label_font = ImageFont.truetype(_ptp_config.value('input_741a1f7473'), 19)
    draw.text((24, 14), '图片文字整体回调 · 寒蝉全圆体 Bold · 实际 GIM 回读', font=title_font, fill='white')
    draw.text((24, 54), '金色、蓝色名札及按钮一起减轻笔画；各自字色、描边、底纹与选中状态保留。', font=label_font, fill='white')
    for x, label in [(32, '原版日文'), (588, '上一版'), (1144, '本次整体回调')]:
        draw.text((x, 106), label, font=title_font, fill='white')
    for number, row in enumerate(rows):
        relative = Path(row['source'])
        y = 154 + number * 215
        draw.text((24, y), ROW_NAMES[number], font=label_font, fill='white')
        paths = [WORK / 'original_images' / relative, PREVIOUS / 'gim' / relative, OUT / 'gim' / relative]
        for x, path in zip((32, 588, 1144), paths):
            image = GIM(path).image
            scale = 3 if image.height < 45 else 2
            zoom = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
            sheet.paste(zoom, (x, y + 34), zoom)
            draw.text((x + 374, y + 61), '原尺寸', font=label_font, fill='white')
            sheet.paste(image, (x + 374, y + 90), image)
    draw.text((24, 1466), '静态资源样张，非游戏截图；放大图使用整数倍像素缩放。尚未生成新版补丁。', font=label_font, fill='white')
    sheet.save(OUT / '全部样张_原版_上一版_整体回调.png')

def verify_sample(row):
    relative = Path(row['source'])
    original = GIM(WORK / 'original_images' / relative)
    previous = GIM(PREVIOUS / 'gim' / relative)
    revised = GIM(OUT / 'gim' / relative)
    mask = np.asarray(Image.open(OUT / 'masks' / relative.with_suffix('.png'))) > 0
    assert revised.data != previous.data, relative
    assert original.image.size == revised.image.size
    assert revised.palette.tobytes() == original.palette.tobytes()
    assert revised.data[:revised.pixel_start] == original.data[:original.pixel_start]
    assert revised.data[revised.pixel_start + revised.pixel_size:] == original.data[original.pixel_start + original.pixel_size:]
    assert np.array_equal(revised.indices[~mask], original.indices[~mask])
    assert revised.encode_indices(revised.indices) == revised.data
    per_label = []
    for label in row['labels']:
        assert label['fill_expand'] == FILL_EXPAND
        assert label['font'] == FONT
        before = native_ink_coverage(previous.image, label)
        after = native_ink_coverage(revised.image, label)
        assert 0 < after < before, (relative, label['text'], before, after)
        per_label.append({'text': label['text'], 'box': label['box'], 'previous_dark_core_pixels': before, 'revised_dark_core_pixels': after, 'dark_fill_reduced': True, 'common_fill_expand_native_px': FILL_EXPAND})
    return {'source': str(relative), 'sha256': hashlib.sha256(revised.data).hexdigest(), 'changed_from_previous': True, 'actual_gim_readback': True, 'dimensions_palette_header_tail_preserved': True, 'outside_text_mask_indices_preserved': True, 'written_byte_roundtrip': True, 'labels': per_label}

def main():
    assert hashlib.sha256((samples.SHARED / FONT).read_bytes()).hexdigest() == FONT_SHA256
    OUT.mkdir(exist_ok=True)
    DURABLE.mkdir(exist_ok=True)
    progress(_ptp_config.value('text_data_56fef95629'))
    style = {'version': 'v5', 'scope': 'all translated non-CG image lettering', 'font_relative': FONT, 'font_sha256': FONT_SHA256, 'fill_expand_native_px': FILL_EXPAND, 'raster_scale': 8, 'fill_method': 'rounded FreeType stroke, separate from outline', 'family_colors': {'name_p': {'fill': '#250438'}}, 'outline_policy': 'retain each original style and state; independent outer mask', 'all_family_weight_calibration': True, 'sample_only': True, 'user_approved': False, 'runtime_tested': False}
    save(OUT / 'image_lettering_style_v5.json', style)
    samples.OUT = OUT
    samples.DURABLE = DURABLE
    samples.main(font_override=FONT, fill_expand=FILL_EXPAND, raster_scale=8, family_style_overrides=style['family_colors'])
    report = json.loads((OUT / 'manifest.json').read_text('utf-8'))
    evidence = report['images']
    checks = [verify_sample(row) for row in evidence]
    make_all_comparison(evidence)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    report.update(updated_at=now, user_request='粗过头了；所有图一起调整；别只改蓝的', source_font_sha256=FONT_SHA256, previous_preview='v4', style_preset=style, native_checks=checks, all_sample_files_changed=True, all_sample_states_dark_fill_reduced=True, pgf_changed=False, full_image_redraw_completed=False, full_patch_built=False)
    save(OUT / 'manifest.json', report)
    for row in evidence:
        relative = Path(row['source'])
        for folder, suffix in [('gim', '.gim'), ('png', '.png'), ('masks', '.png')]:
            source = OUT / folder / relative.with_suffix(suffix)
            target = DURABLE / folder / relative.with_suffix(suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    for name in ['全部样张_原版_上一版_整体回调.png', 'manifest.json', 'image_lettering_style_v5.json']:
        shutil.copyfile(OUT / name, DURABLE / name)
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text('utf-8'))
    state.update(updated_at=now, phase='全部图片样张统一减轻笔画v5，实际GIM回读通过，待视觉确认', revision_image_preview=str(DURABLE), revision_image_preview_approved=False, revision_image_fill_expand_px=FILL_EXPAND, revision_image_family_overrides=style['family_colors'], revision_image_style_preset=str(DURABLE / 'image_lettering_style_v5.json'), revision_full_patch_built=False)
    save(state_path, state)
    ledger_path = REPORT / '修订缺陷台账_20261208.json'
    ledger = json.loads(ledger_path.read_text('utf-8'))
    ledger.update(updated_at=now, latest_image_request='所有图片一起减轻笔画，统一协调字重', latest_image_preview=str(DURABLE), full_revision_packaged=False)
    for issue in ledger['issues']:
        if issue['id'] in ('IMAGE_FILL_WEIGHT', 'BLUE_NAMEPLATE_WEIGHT'):
            issue.update(status='superseded_by_uniform_v5_preview', user_approved=False, superseding_preview=str(DURABLE))
    issue = next((entry for entry in ledger['issues'] if entry['id'] == 'IMAGE_WEIGHT_BALANCE'), None)
    if issue is None:
        issue = {'id': 'IMAGE_WEIGHT_BALANCE'}
        ledger['issues'].append(issue)
    issue.update(status='actual_gim_preview_ready', previous_preview='v4 too bold per user', requested_scope='all image lettering together', common_fill_expand_native_px=FILL_EXPAND, sample_files=len(checks), sample_states=sum((len(row['labels']) for row in checks)), all_sample_files_changed=True, all_states_fill_reduced=True, full_redraw_completed=False, user_approved=False)
    save(ledger_path, ledger)
    progress(f'全部图片样张统一回调v5已生成：6张GIM、8处文字/状态均较v4减轻深色笔画，逐张确认文件变化；原尺寸、调色板、头尾和文字蒙版外索引保留。全套对比已归档{DURABLE}，仍为样张，待目视确认。')
if __name__ == '__main__':
    main()
