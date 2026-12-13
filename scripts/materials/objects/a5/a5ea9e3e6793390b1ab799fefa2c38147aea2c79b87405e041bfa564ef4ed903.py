"""Restore original blue-plate ink color and calibrate its fill independently."""
import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageColor
import build_image_samples as samples
from gim_native import GIM
from revision_support import WORK, REPORT, save, progress
OUT = WORK / 'image_bolder_preview_v4'
DURABLE = REPORT / '图片文字加粗预览_v4_蓝底修正_20261208'
PREVIOUS = WORK / 'image_bolder_preview_v3'
FONT = 'chill-round-v3.200/ChillRoundFBold.otf'
FONT_SHA256 = '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'
BLUE_STYLE = {'fill': '#250438', 'fill_expand': 0.375}

def verify_blue_row(row):
    relative = Path(row['source'])
    original = GIM(WORK / 'original_images' / relative)
    previous = GIM(PREVIOUS / 'gim' / relative)
    revised = GIM(OUT / 'gim' / relative)
    mask = np.asarray(Image.open(OUT / 'masks' / relative.with_suffix('.png'))) > 0
    assert revised.image.size == original.image.size
    assert original.palette.tobytes() == revised.palette.tobytes()
    assert revised.data[:revised.pixel_start] == original.data[:original.pixel_start]
    assert revised.data[revised.pixel_start + revised.pixel_size:] == original.data[original.pixel_start + original.pixel_size:]
    assert np.array_equal(revised.indices[~mask], original.indices[~mask])
    assert revised.encode_indices(revised.indices) == revised.data
    label = row['labels'][0]
    x0, y0, x1, y1 = label['box']

    def ink_pixels(native):
        a = np.asarray(native.image)[y0:y1, x0:x1].astype(np.int32)
        return int(((a[..., 0] < 80) & (a[..., 1] < 55) & (a[..., 2] < 100) & (a[..., 3] > 235)).sum())
    before = ink_pixels(previous)
    after = ink_pixels(revised)
    assert after > before + 30, (relative, before, after)
    desired = np.asarray(ImageColor.getrgb(label['fill']), dtype=np.float32)
    palette = revised.palette.astype(np.float32)
    distance = np.sum((palette[:, :3] - desired) ** 2, axis=1)
    distance[palette[:, 3] < 250] = float('inf')
    index = int(distance.argmin())
    used = int((revised.indices[y0:y1, x0:x1] == index).sum())
    assert used >= 20, (relative, index, used)
    return {'source': row['source'], 'source_sha256': hashlib.sha256(original.data).hexdigest(), 'previous_sha256': hashlib.sha256(previous.data).hexdigest(), 'revised_sha256': hashlib.sha256(revised.data).hexdigest(), 'previous_dark_purple_pixels': before, 'revised_dark_purple_pixels': after, 'native_opaque_fill_index': index, 'native_opaque_fill_rgba': revised.palette[index].tolist(), 'native_opaque_fill_pixels': used, 'dimensions_palette_header_tail_preserved': True, 'outside_text_mask_indices_preserved': True, 'gim_written_byte_roundtrip': True}

def make_blue_comparison(rows):
    sheet = Image.new('RGB', (1560, 690), '#59646c')
    draw = ImageDraw.Draw(sheet)
    title_font = ImageFont.truetype(_ptp_config.value('input_e8ab6326d1'), 25)
    label_font = ImageFont.truetype(_ptp_config.value('input_e8ab6326d1'), 20)
    draw.text((24, 14), '蓝底名札单独修正 · 寒蝉全圆体 Bold · 实际 GIM 回读', font=title_font, fill='white')
    draw.text((24, 54), '采用原图深紫色字心，加粗填充笔画；浅色描边、蓝色底纹和装饰保留。', font=label_font, fill='white')
    for x, label in [(32, '原版日文'), (548, '上一版中文'), (1064, '本次蓝底修正')]:
        draw.text((x, 108), label, font=title_font, fill='white')
    for number, row in enumerate(rows):
        relative = Path(row['source'])
        y = 164 + number * 225
        draw.text((24, y), row['labels'][0]['text'], font=label_font, fill='white')
        paths = [WORK / 'original_images' / relative, PREVIOUS / 'gim' / relative, OUT / 'gim' / relative]
        for x, path in zip((32, 548, 1064), paths):
            image = GIM(path).image
            zoom = image.resize((image.width * 3, image.height * 3), Image.Resampling.NEAREST)
            sheet.paste(zoom, (x, y + 36), zoom)
            draw.text((x, y + 156), '原尺寸：', font=label_font, fill='white')
            sheet.paste(image, (x + 96, y + 154), image)
    draw.text((24, 646), '静态资源预览，非游戏截图。金色名札和按钮保持上一版；本图仅核对蓝底文字。', font=label_font, fill='white')
    sheet.save(OUT / '蓝底名札_原版_上一版_修正版.png')

def main():
    assert hashlib.sha256((samples.SHARED / FONT).read_bytes()).hexdigest() == FONT_SHA256
    OUT.mkdir(exist_ok=True)
    DURABLE.mkdir(exist_ok=True)
    progress(_ptp_config.value('text_data_977506691f'))
    samples.OUT = OUT
    samples.DURABLE = DURABLE
    samples.main(font_override=FONT, fill_expand=0.25, raster_scale=8, family_style_overrides={'name_p': BLUE_STYLE})
    report = json.loads((OUT / 'manifest.json').read_text('utf-8'))
    evidence = report['images']
    blue_rows = [row for row in evidence if Path(row['source']).name.startswith('name_p_')]
    checks = [verify_blue_row(row) for row in blue_rows]
    frozen = []
    for row in evidence:
        relative = Path(row['source'])
        if relative.name.startswith('name_p_'):
            continue
        previous = (PREVIOUS / 'gim' / relative).read_bytes()
        revised = (OUT / 'gim' / relative).read_bytes()
        assert revised == previous, relative
        frozen.append({'source': str(relative), 'sha256': hashlib.sha256(revised).hexdigest(), 'byte_identical_to_v3': True})
    make_blue_comparison(blue_rows)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    report.update(updated_at=now, user_request='蓝色底的怎么没加粗', cause='previous blue fill selected pale purple-gray antialias transition instead of original dark-purple core; v3 expansion insufficient for requested appearance', source_font=str(samples.SHARED / FONT), source_font_sha256=FONT_SHA256, blue_family_style=BLUE_STYLE, original_blue_core_examples={'name_p_ace': [[39, 6, 59, 255], [25, 2, 47, 250]], 'name_p_engei_head': [[26, 0, 47, 255], [37, 4, 56, 255]]}, native_blue_checks=checks, frozen_other_samples=frozen, pgf_changed=False, full_patch_built=False)
    save(OUT / 'manifest.json', report)
    for row in evidence:
        relative = Path(row['source'])
        for folder, suffix in [('gim', '.gim'), ('png', '.png'), ('masks', '.png')]:
            source = OUT / folder / relative.with_suffix(suffix)
            target = DURABLE / folder / relative.with_suffix(suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    for name in ['蓝底名札_原版_上一版_修正版.png', 'manifest.json']:
        shutil.copyfile(OUT / name, DURABLE / name)
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text('utf-8'))
    state.update(updated_at=now, phase='蓝底名札深紫字心及独立加粗v4实际GIM样张已制作，待视觉确认', revision_image_preview=str(DURABLE), revision_image_preview_approved=False, revision_image_family_overrides={'name_p': BLUE_STYLE}, revision_full_patch_built=False)
    save(state_path, state)
    ledger_path = REPORT / '修订缺陷台账_20261208.json'
    ledger = json.loads(ledger_path.read_text('utf-8'))
    ledger.update(updated_at=now, latest_image_request='蓝底名札须明显加粗并恢复原图深紫字心', latest_image_preview=str(DURABLE), full_revision_packaged=False)
    issue = next((entry for entry in ledger['issues'] if entry['id'] == 'BLUE_NAMEPLATE_WEIGHT'), None)
    if issue is None:
        issue = {'id': 'BLUE_NAMEPLATE_WEIGHT'}
        ledger['issues'].append(issue)
    issue.update(status='actual_gim_preview_ready', previous_preview='v3 visually insufficient per user', fill='#250438', fill_expand_native_px=0.375, sample_files=len(checks), native_dark_core_checks=True, other_sample_gim_unchanged=True, full_redraw_completed=False, user_approved=False)
    save(ledger_path, ledger)
    progress(f'蓝底名札v4实际GIM样张已生成并回读：短名/长名深紫色字心均增加，原调色板及文字蒙版外索引保持；其余4张金色名札/按钮与v3逐字节相同。新预览位于{DURABLE}，待目视确认，未打包新版补丁。')
if __name__ == '__main__':
    main()
