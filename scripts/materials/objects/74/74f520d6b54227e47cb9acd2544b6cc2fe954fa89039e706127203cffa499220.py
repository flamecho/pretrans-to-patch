"""Clear source lettering completely before any Chinese is composited."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
import argparse
import hashlib
import json
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from revision_support import WORK, REPORT, save, progress
sys.path.insert(0, str(WORK / '_deps_opencv'))
import cv2
from gim_native import GIM
from build_image_samples import name_background
OUT = WORK / 'clean_images_v3'

def clean_regions(row):
    """Source lettering bounds are independent from new Chinese placement."""
    name = Path(row['source']).stem
    boxes = [item['box'] for item in row['labels']]
    if name.startswith('option_btn_'):
        return [[13, 5, 120, 31], [13, 43, 120, 69]]
    if name.startswith('title_btn_'):
        return [[11, 3, 90, 26], [11, 32, 90, 55]]
    if name.startswith('icon_') and row['clean_strategy'] == 'light_ink':
        return [[59, 25, 360, 82]]
    if name.startswith('cgm_chhead_'):
        return [[10, 7, 110, 35], [122, 7, 203, 35], [273, 7, 311, 35]]
    if name.startswith('cgm_head_'):
        return [[12, 7, 120, 35], [122, 7, 203, 35]]
    if name.startswith('cgm_thumb_'):
        return [[1, 29, 108, 51]]
    if name.startswith('charasel_par_'):
        return [[27, 94, 125, 145], [27, 316, 125, 367]]
    return boxes

def dilate(mask, radius=2):
    return ndimage.binary_dilation(mask, iterations=radius)

def original_ink_mask(a, box, strategy):
    x0, y0, x1, y1 = box
    restricted = np.zeros(a.shape[:2], bool)
    restricted[max(0, y0):min(a.shape[0], y1), max(0, x0):min(a.shape[1], x1)] = True
    r, g, b, alpha = [a[..., i].astype(np.int32) for i in range(4)]
    if strategy in ('caption_ink',):
        core = ((r - 72) ** 2 + (g - 6) ** 2 + (b - 1) ** 2 < 26 ** 2) & (alpha > 220)
        if not (core & restricted).any():
            core = (r > g * 1.12) & (g < b * 1.4) & (r < 150) & (g < 110)
        radius = 2
    elif strategy in ('button_ink', 'brown_ink', 'card_name', 'header_ink', 'settings_ink'):
        core = (r < 205) & (g < 125) & (b < 150) & (r > g * 1.15) & (alpha > 100)
        if strategy == 'card_name':
            core = (g < r * 0.96) & (b < g * 0.9) & (r < 160)
        radius = 2
    elif strategy in ('dark_ink', 'card_place'):
        core = (r < 125) & (g < 115) & (b < 125) & (alpha > 100)
        if strategy == 'card_place':
            core |= (r > 165) & (g > 110) & (b < 140)
        radius = 2
    elif strategy in ('light_ink',):
        core = (r > 175) & (g > 160) & (b > 155) & (alpha > 150)
        radius = 2
    elif strategy == 'volume_ink':
        core = (r > 175) & (g > 150) & (b > 95) | (r < 160) & (g < 95) & (b < 95) & (r > g * 1.15)
        radius = 2
    elif strategy == 'gear_name':
        yy, xx = np.indices(a.shape[:2])
        cy = 31 if y0 < 62 else 93
        radial = (xx - 31) ** 2 + (yy - cy) ** 2
        restricted &= (radial > 20 ** 2) & (radial < 32 ** 2) & (yy > cy - 14)
        core = (r < 170) & (g < 115) & (b < 95) & (alpha > 100)
        radius = 1
    elif strategy == 'empty_overlay':
        core = (r < 100) & (g < 100) & (b < 100) & (alpha > 220)
        radius = 1
    else:
        raise AssertionError(strategy)
    core &= restricted
    mask = dilate(core, radius) & restricted
    if strategy in ('light_ink', 'card_name'):
        mask = restricted
    return mask

def clean_one(row):
    relative = Path(row['source'])
    native = GIM(WORK / 'original_images' / relative)
    a = np.asarray(native.image).copy()
    strategy = row['clean_strategy']
    mask = np.zeros(a.shape[:2], bool)
    if strategy == 'name_family':
        bg = name_background(row['family'])
        allowed = np.zeros(mask.shape, bool)
        for item in row['labels']:
            x0, y0, x1, y1 = item['box']
            allowed[y0:y1, x0:x1] = True
        diff = np.max(np.abs(a.astype(np.int32) - bg.astype(np.int32)), axis=2)
        mask = dilate((diff > 3) & allowed, 1) & allowed
        clean = a.copy()
        clean[mask] = bg[mask]
    elif strategy == 'transparent':
        mask = a[..., 3] > 0
        clean = a.copy()
        clean[mask] = [0, 0, 0, 0]
    elif strategy == 'light_ink':
        paths = sorted((WORK / 'decoded_images/image/sysimage').glob('icon_sys*.png'))
        paths += [WORK / 'decoded_images/image/sysimage/icon_screen.png']
        stack = np.stack([np.asarray(Image.open(p).convert('RGBA')) for p in paths]).astype(np.int32)
        color = np.median(stack[:, 25:83, 63:358, :3], axis=(0, 2))
        yy, xx = np.indices(a.shape[:2])
        bg = a.copy()
        for y in range(25, 83):
            expected = color[y - 25]
            dist = ((stack[:, y, :, :3] - expected) ** 2).sum(2)
            selected = dist.argmin(0)
            bg[y] = stack[selected, y, np.arange(a.shape[1])]
        for box in clean_regions(row):
            x0, y0, x1, y1 = box
            mask[y0:y1, x0:x1] = True
        clean = a.copy()
        clean[mask] = bg[mask]
    else:
        for box in clean_regions(row):
            mask |= original_ink_mask(a, box, strategy)
        assert mask.any(), (relative, 'no original lettering selected')
        filled = cv2.inpaint(a[..., :3], mask.astype(np.uint8) * 255, 3, cv2.INPAINT_TELEA)
        clean = a.copy()
        clean[mask, :3] = filled[mask]
    assert np.array_equal(clean[~mask], a[~mask])
    png = OUT / 'png' / relative.with_suffix('.png')
    png.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(clean).save(png)
    mp = OUT / 'masks' / relative.with_suffix('.png')
    mp.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(mask.astype(np.uint8) * 255).save(mp)
    return dict(source=row['source'], clean_png=str(png), clean_mask=str(mp), clean_strategy=strategy, mask_pixels=int(mask.sum()), original_sha256=hashlib.sha256(native.data).hexdigest(), clean_rgba_sha256=hashlib.sha256(clean.tobytes()).hexdigest(), outside_clean_mask_original_rgba=True, embedded_text=False)

def sheets(rows):
    font = ImageFont.truetype(_ptp_config.value('input_594add1ffc'), 17)
    target = OUT / 'review_sheets'
    target.mkdir(exist_ok=True)
    for page in range((len(rows) + 23) // 24):
        sheet = Image.new('RGB', (1600, 8 * 200), '#59646c')
        d = ImageDraw.Draw(sheet)
        for i, row in enumerate(rows[page * 24:(page + 1) * 24]):
            x = i % 3 * 533
            y = i // 3 * 200
            original = GIM(WORK / 'original_images' / row['source']).image
            clean = Image.open(row['clean_png']).convert('RGBA')
            d.text((x + 4, y + 3), Path(row['source']).name, font=font, fill='white')
            for xx, img in [(x + 5, original), (x + 270, clean)]:
                image = img.copy()
                image.thumbnail((254, 166))
                sheet.paste(image, (xx, y + 30), image)
        sheet.save(target / f'clear_review_{page + 1:02d}.png')

def main():
    OUT.mkdir(exist_ok=True)
    catalog = json.loads((WORK / 'text_audit/image_translation_catalog.json').read_text('utf-8'))
    rows = []
    for i, row in enumerate(catalog['images']):
        rows.append(clean_one(row))
        if i % 50 == 0:
            print('CLEAN', i, '/', len(catalog['images']), flush=True)
        if i and i % 100 == 0:
            progress(f'已输出{i}张无字底图，嵌字尚未开始；逐张保存清字蒙版和清字后原始像素校验。')
    save(OUT / 'manifest.json', {'stage': 'clean_before_type', 'images': rows, 'embedded_text': False, 'source_count': len(rows), 'runtime_tested': False, 'visual_review_completed': False})
    sheets(rows)
    progress(f'{len(rows)}张清字底图已单独输出，当前未嵌中文；原图/无字底图联系表已生成，下一步按组检查残字及底纹修复。')
if __name__ == '__main__':
    main()
