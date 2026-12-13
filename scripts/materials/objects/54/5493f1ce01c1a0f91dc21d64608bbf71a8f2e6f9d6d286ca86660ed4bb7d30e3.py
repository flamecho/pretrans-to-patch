"""New image-only fill-weight preview, independently reopened from GIM bytes."""
import _ptp_source_config_461353dc2a as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from revision_support import WORK, REPORT, save, progress
from gim_native import GIM
import build_image_samples as samples
FONT_RELATIVE = 'chill-round-v3.200/ChillRoundFBold.otf'
FONT_PATH = samples.SHARED / FONT_RELATIVE
FONT_SHA256 = '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'
PREVIOUS = WORK / 'uniform_bold_preview_v1/images'
OUT = WORK / 'image_bolder_preview_v2'
DURABLE = REPORT / '图片文字加粗预览_v2_20261208'

def make_comparison(evidence):
    sheet = Image.new('RGB', (1620, 1360), '#59646c')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(_ptp_config.value('input_55e5c748a2'), 24)
    small = ImageFont.truetype(_ptp_config.value('input_55e5c748a2'), 18)
    draw.text((24, 15), '图片文字加粗 · 寒蝉全圆体 Bold · 实际游戏 GIM 回读', font=font, fill='white')
    draw.text((24, 52), '加粗填充笔画，浅色描边另行保留；同时显示普通与选中状态。', font=small, fill='white')
    for x, title in [(38, '原版日文'), (565, '上一版中文 Bold'), (1092, '本次加粗中文 Bold')]:
        draw.text((x, 92), title, font=font, fill='white')
    for i, row in enumerate(evidence):
        y = 139 + i * 197
        relative = Path(row['source'])
        draw.text((24, y), relative.name, font=small, fill='white')
        paths = [WORK / 'original_images' / relative, PREVIOUS / 'gim' / relative, OUT / 'gim' / relative]
        for x, path in zip((38, 565, 1092), paths):
            image = GIM(path).image
            scale = 3 if image.height < 45 else 2
            zoom = image.resize((image.width * scale, image.height * scale), Image.Resampling.NEAREST)
            sheet.paste(zoom, (x, y + 30), zoom)
            sheet.paste(image, (x + 348, y + 110), image)
    draw.text((24, 1330), 'CPU静态预览，非游戏截图。每格右下为原始像素尺寸；上方为整数倍像素放大。', font=small, fill='white')
    sheet.save(OUT / '原版_上一版_加粗版_名札按钮对比.png')

def native_ink_coverage(image, label):
    """Count actual palette-decoded core ink, excluding light edge and texture."""
    from PIL import ImageColor
    x0, y0, x1, y1 = label['box']
    rgba = np.asarray(image.convert('RGBA'))[y0:y1, x0:x1].astype(np.float32)
    fill = np.asarray(ImageColor.getrgb(label['fill']), dtype=np.float32)
    distance = np.sum((rgba[..., :3] - fill) ** 2, axis=2)
    return int(((distance <= 60 ** 2) & (rgba[..., 3] >= 224)).sum())

def verify_native(evidence):
    checks = []
    for row in evidence:
        relative = Path(row['source'])
        original = GIM(WORK / 'original_images' / relative)
        previous = GIM(PREVIOUS / 'gim' / relative)
        revised = GIM(OUT / 'gim' / relative)
        mask = np.asarray(Image.open(OUT / 'masks' / relative.with_suffix('.png'))) != 0
        assert revised.data[:revised.pixel_start] == original.data[:original.pixel_start]
        assert revised.data[revised.pixel_start + revised.pixel_size:] == original.data[original.pixel_start + original.pixel_size:]
        assert np.array_equal(revised.indices[~mask], original.indices[~mask])
        assert revised.encode_indices(revised.indices) == revised.data
        label_checks = []
        for label in row['labels']:
            before = native_ink_coverage(previous.image, label)
            after = native_ink_coverage(revised.image, label)
            assert after > before, (relative, label['text'], before, after)
            label_checks.append({'text': label['text'], 'box': label['box'], 'previous_dark_core_pixels': before, 'bolder_dark_core_pixels': after, 'native_dark_core_increased': True})
        checks.append({'source': row['source'], 'sha256': row['sha256'], 'dimensions': list(revised.image.size), 'source_palette_header_metadata_preserved': True, 'outside_text_mask_indices_preserved': True, 'written_gim_byte_roundtrip': True, 'labels': label_checks})
    return checks

def main(preview_id='v2', fill_expand=0.5):
    global OUT, DURABLE
    assert preview_id.replace('_', '').isalnum()
    OUT = WORK / f'image_bolder_preview_{preview_id}'
    DURABLE = REPORT / f'图片文字加粗预览_{preview_id}_20261208'
    assert hashlib.sha256(FONT_PATH.read_bytes()).hexdigest() == FONT_SHA256
    OUT.mkdir(exist_ok=True)
    DURABLE.mkdir(exist_ok=True)
    progress(f'开始图片文字加粗修订{preview_id}：寒蝉全圆体Bold保留，深色字面以圆角轮廓向外扩展{fill_expand}原生像素，浅色外描边独立生成；本轮仅制作新的GIM小样，不改动四套PGF或旧成品。')
    samples.OUT = OUT
    samples.DURABLE = DURABLE
    samples.main(font_override=FONT_RELATIVE, fill_expand=fill_expand, raster_scale=8)
    report = json.loads((OUT / 'manifest.json').read_text('utf-8'))
    evidence = report['images']
    checks = verify_native(evidence)
    make_comparison(evidence)
    required = set(''.join((label['text'] for row in evidence for label in row['labels'])))
    with TTFont(FONT_PATH) as font:
        cmap = font.getBestCmap()
        missing = sorted((c for c in required if cmap.get(ord(c)) in (None, '.notdef')))
    assert not missing
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    report.update(updated_at=now, user_request='图片上的文字需要加粗', source_font=str(FONT_PATH), source_font_sha256=FONT_SHA256, fill_method='rounded FreeType stroke as a separate fill mask', outer_outline_policy='original colors and original thickness outside the expanded fill', unchanged_pgf_preview=str(REPORT / '统一寒蝉Bold预览_20261208'), coverage={'sample_characters': len(required), 'sample_missing': missing, 'final_image_corpus_checked': False}, native_checks=checks, all_native_dark_core_increased=True, full_patch_built=False)
    save(OUT / 'manifest.json', report)
    for name in ['原版_上一版_加粗版_名札按钮对比.png', '名札与按钮_原图风格重绘对比.png', 'manifest.json']:
        shutil.copyfile(OUT / name, DURABLE / name)
    for row in evidence:
        relative = Path(row['source'])
        for folder, suffix in [('gim', '.gim'), ('png', '.png'), ('masks', '.png')]:
            source = OUT / folder / relative.with_suffix(suffix)
            target = DURABLE / folder / relative.with_suffix(suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
    state_path = REPORT / '当前阶段.json'
    state = json.loads(state_path.read_text('utf-8'))
    state.update(updated_at=now, phase=f'图片字面加粗{preview_id}实际GIM样张已制作，待视觉确认', revision_image_preview=str(DURABLE), revision_image_preview_approved=False, revision_image_fill_expand_px=fill_expand, revision_full_patch_built=False)
    save(state_path, state)
    ledger_path = REPORT / '修订缺陷台账_20261208.json'
    ledger = json.loads(ledger_path.read_text('utf-8'))
    ledger.update(updated_at=now, latest_image_request='图片字面填充笔画加粗，原描边及状态保留', latest_image_preview=str(DURABLE), full_revision_packaged=False)
    issue = next((entry for entry in ledger['issues'] if entry['id'] == 'IMAGE_FILL_WEIGHT'), None)
    if issue is None:
        issue = {'id': 'IMAGE_FILL_WEIGHT'}
        ledger['issues'].append(issue)
    issue.update(status='actual_gim_preview_ready', sample_files=len(checks), sample_states=sum((len(row['labels']) for row in checks)), fill_expand_native_px=fill_expand, palette_decoded_core_ink_increased=True, full_redraw_completed=False, user_approved=False)
    save(ledger_path, ledger)
    progress(f'图片文字加粗{preview_id}样张已完成：{len(checks)}张实际GIM、8处文字/状态回读确认深色笔画增加；尺寸、调色板、头尾及文字蒙版外索引像素保留。新旧对比已写入{DURABLE}；仍为样张，未生成新版补丁。')
    print(OUT / '原版_上一版_加粗版_名札按钮对比.png')
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--preview-id', default='v2')
    parser.add_argument('--fill-expand', type=float, default=0.5)
    options = parser.parse_args()
    main(options.preview_id, options.fill_expand)
