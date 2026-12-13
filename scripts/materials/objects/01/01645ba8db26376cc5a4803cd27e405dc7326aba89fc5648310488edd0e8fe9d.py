"""Recover shared blank UI textures from aligned, text-masked originals."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
from revision_support import WORK, save, progress
from gim_native import GIM
from build_image_samples import heal, name_background
from clean_image_text import clean_regions, original_ink_mask
OUT = WORK / 'blank_templates_v2'

def group_key(row):
    name = Path(row['source']).stem
    for prefix in ('option_btn_', 'title_btn_', 'mode_', 'cgm_chhead_'):
        if name.startswith(prefix):
            return prefix.rstrip('_')
    if name.startswith(('icon_sys', 'icon_screen')):
        return 'system_message'
    if name.startswith('option_plate_') and name != 'option_plate_volume':
        return 'settings_plate'
    if name == 'option_vplate':
        return 'settings_plate'
    if name.startswith('cgm_head_'):
        return 'cgm_chhead'
    if name.startswith('map_gen_btn_'):
        return 'map_gen_btn'
    if name.startswith('map_par_btn_'):
        return 'map_par_btn'
    if name.startswith('name_o_'):
        return 'name_o'
    if name.startswith('name_p_'):
        return 'name_p'
    if name.startswith('cgm_arraw'):
        return name.split('_gen')[0].split('_par')[0]
    if name.startswith('charasel_gen_'):
        return 'charasel_gen'
    if name.startswith(('m_', 't_')):
        return None
    return None

def source_mask(row, a):
    mask = np.zeros(a.shape[:2], bool)
    if row['clean_strategy'] == 'name_family':
        bg = name_background(row['family'])
        for x0, y0, x1, y1 in clean_regions(row):
            mask[y0:y1, x0:x1] = True
        diff = np.max(np.abs(a.astype(int) - bg.astype(int)), axis=2) > 3
        return ndimage.binary_dilation(mask & diff, iterations=1) & mask
    if row['clean_strategy'] == 'light_ink':
        for x0, y0, x1, y1 in clean_regions(row):
            mask[y0:y1, x0:x1] = True
        bright = np.min(a[:, :, :3], axis=2) > 130
        return ndimage.binary_dilation(bright & mask, iterations=2) & mask
    for box in clean_regions(row):
        mask |= original_ink_mask(a, box, row['clean_strategy'])
    r, g, b = [a[..., i].astype(np.int32) for i in range(3)]
    allowed = np.zeros(mask.shape, bool)
    for x0, y0, x1, y1 in clean_regions(row):
        allowed[y0:y1, x0:x1] = True
    if row['clean_strategy'] in ('brown_ink', 'header_ink'):
        core = (r > g * 1.27) & (g < 190) & (b < 175) & (a[..., 3] > 200)
        mask |= ndimage.binary_dilation(core & allowed, iterations=2) & allowed
    if row['clean_strategy'] == 'settings_ink':
        core = (r < 145) & (g < 107) & (b < 100) & (a[..., 3] > 200)
        mask |= ndimage.binary_dilation(core & allowed, iterations=1) & allowed
    return ndimage.binary_dilation(mask, iterations=1)

def merge_group(key, rows):
    natives = [GIM(WORK / 'original_images' / r['source']) for r in rows]
    assert len({g.image.size for g in natives}) == 1, key
    stack = np.stack([np.asarray(g.image) for g in natives])
    masks = np.stack([source_mask(r, a) for r, a in zip(rows, stack)])
    empty = []
    if key in ('cgm_arrawl', 'cgm_arrawr'):
        path = WORK / 'original_images/image/sysimage' / f'{key}.gim'
        if path.exists():
            empty = [path]
            stack = np.concatenate([stack, np.asarray(GIM(path).image)[None]], axis=0)
            masks = np.concatenate([masks, np.zeros_like(masks[0])[None]], axis=0)
    valid = ~masks
    if key in ('option_btn', 'title_btn'):
        r, g, b = [stack[..., i].astype(np.int32) for i in range(3)]
        pink = (r > 215) & (b > g + 5) & (stack[..., 3] > 240)
        yy, xx = np.indices(stack.shape[1:3])
        protected = np.zeros(yy.shape, bool)
        for row in rows:
            for x0, y0, x1, y1 in clean_regions(row):
                protected[y0:y1, x0:x1] = True
        valid = np.where(protected[None], pink, valid)
        masks = ~valid
    counts = valid.sum(0)
    holes = counts == 0
    filtered = np.where(valid[:, :, :, None], stack.astype(np.float32), np.nan)
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        median = np.nanmedian(filtered, axis=0)
    median = np.nan_to_num(median)
    dist = ((stack.astype(np.float32) - median[None]) ** 2).sum(3)
    dist[masks] = float('inf')
    pick = dist.argmin(0)
    yy, xx = np.indices(pick.shape)
    result = stack[pick, yy, xx].copy()
    if key in ('name_o', 'name_p'):
        result = name_background(key).copy()
        holes[:] = False
    else:
        result[holes] = 0
        if holes.any():
            result = np.asarray(heal(Image.fromarray(result), holes))
    target = OUT / 'png' / f'{key}.png'
    target.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(result).save(target)
    cp = OUT / 'confidence' / f'{key}.png'
    cp.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.minimum(counts, 255).astype(np.uint8)).save(cp)
    hp = OUT / 'holes' / f'{key}.png'
    hp.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(holes.astype(np.uint8) * 255).save(hp)
    return dict(group=key, template=str(target), source_members=[r['source'] for r in rows], empty_donors=[str(p.relative_to(WORK / 'original_images')) for p in empty], source_count=len(stack), same_native_dimensions=list(natives[0].image.size), known_background_pixels=int((counts > 0).sum()), residual_occluded_pixels=int(holes.sum()), rgba_sha256=hashlib.sha256(result.tobytes()).hexdigest(), review_status='pending_visual_review')

def main():
    OUT.mkdir(exist_ok=True)
    catalog = json.loads((WORK / 'text_audit/image_translation_catalog.json').read_text('utf-8'))['images']
    groups = defaultdict(list)
    for row in catalog:
        key = group_key(row)
        if key:
            groups[key].append(row)
    reports = []
    for key, rows in groups.items():
        reports.append(merge_group(key, rows))
        print('MERGED', key, len(rows), flush=True)
    save(OUT / 'manifest.json', {'strategy': 'same-coordinate original pixels from unlettered donors first; only remaining group holes harmonically filled', 'groups': reports, 'user_request': '对照多个同类图片合并干净空白模板', 'font_embedded': False, 'visual_review_completed': False})
    font = ImageFont.truetype(_ptp_config.value('input_2f72464755'), 19)
    sheet = Image.new('RGB', (1440, (len(reports) + 2) // 3 * 280), '#59646c')
    d = ImageDraw.Draw(sheet)
    for i, row in enumerate(reports):
        x = i % 3 * 480
        y = i // 3 * 280
        im = Image.open(row['template']).convert('RGBA')
        im.thumbnail((460, 230))
        d.text((x + 5, y + 4), row['group'] + ' · ' + str(row['source_count']) + '张原图', font=font, fill='white')
        sheet.paste(im, (x + 5, y + 35), im)
    sheet.save(OUT / '同类原图合并_空白模板总览.png')
    progress(f'已按用户建议，从同类原图建立{len(reports)}组空白模板，优先拼合同位置未被文字覆盖的真实底纹；逐组保存来源、可用像素数量和仍被遮挡的小块，准备视觉复核后用于全量清字。')
if __name__ == '__main__':
    main()
