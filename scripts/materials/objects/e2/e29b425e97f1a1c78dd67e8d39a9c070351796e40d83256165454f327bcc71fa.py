"""Prepare localized sprite previews with source-style text masks."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import json
import sys
from pathlib import Path
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK / 'tools312'), str(WORK)]
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage
import image_localize_v014 as base
BUILD = WORK / 'build_v015_20261211'
PREV = BUILD / 'ui_image_preview'
FONT = Path(_ptp_config.value('input_d8d9aa57aa'))
EXTRA = _ptp_config.value('extra_ee8d53908c')
ZH = {**base.ZH, **EXTRA}
ZH['SH06_ch_01'] = '亚历山大'
ZH['SH06_ch_01_on'] = '亚历山大'
ZH['SH06_ch_02'] = '萨宾'
ZH['SH06_ch_02_on'] = '萨宾'
ZH['SH06_ch_03'] = '克雷文'
ZH['SH06_ch_03_on'] = '克雷文'
ZH['SH06_ch_04'] = '拉斐尔'
ZH['SH06_ch_04_on'] = '拉斐尔'
ZH['SH06_ch_05'] = '乔纳斯'
ZH['SH06_ch_05_on'] = '乔纳斯'
ZH['SH06_ch_06'] = '马因斯特'
ZH['SH06_ch_06_on'] = '马因斯特'
ZH['SH06_ch_07'] = '卡米拉'
ZH['SH06_ch_07_on'] = '卡米拉'
ZH['SH06_ch_08'] = '蒙特贝罗'
ZH['SH06_ch_08_on'] = '蒙特贝罗'
ZH['SH06_ch_09'] = '蒙特贝罗'
ZH['SH06_ch_09_on'] = '蒙特贝罗'
ZH['SH06_ch_10'] = '安'
ZH['SH06_ch_10_on'] = '安'
ZH['SH06_ch_11'] = '拉乌尔'
ZH['SH06_ch_11_on'] = '拉乌尔'
ZH['SH06_ch_12'] = '近藤宗助'
ZH['SH06_ch_12_on'] = '近藤宗助'
ZH['SH06_ch_13'] = '克雷文'
ZH['SH06_ch_13_on'] = '克雷文'
ZH['SH06_ch_14'] = '列斯塔特'
ZH['SH06_ch_14_on'] = '列斯塔特'
ZH['SH06_ch_15'] = '爱德华'
ZH['SH06_ch_15_on'] = '爱德华'
ZH['SH06_ch_16'] = '其他'
ZH['SH06_ch_16_on'] = '其他'

def candidate_mask(src: Image.Image, name: str) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    arr = np.array(src.convert('RGBA'), dtype=np.uint8, copy=True)
    rgb = arr[:, :, :3].astype(np.int16)
    alpha = arr[:, :, 3]
    hi = rgb.max(axis=2)
    lo = rgb.min(axis=2)
    white = (lo > 132) & (hi > 184)
    gold = (rgb[:, :, 0] > 155) & (rgb[:, :, 1] > 112) & (rgb[:, :, 0] - rgb[:, :, 2] > 38) & (hi > 178)
    candidate = (white | gold) & (alpha > 48)
    labels, count = ndimage.label(candidate, structure=np.ones((3, 3), dtype=np.uint8))
    sizes = np.bincount(labels.ravel(), minlength=count + 1)
    h, w = candidate.shape
    yy, xx = np.indices(labels.shape)
    active = labels.ravel()
    min_x = np.full(count + 1, w, dtype=np.int32)
    min_y = np.full(count + 1, h, dtype=np.int32)
    max_x = np.full(count + 1, -1, dtype=np.int32)
    max_y = np.full(count + 1, -1, dtype=np.int32)
    np.minimum.at(min_x, active, xx.ravel())
    np.minimum.at(min_y, active, yy.ravel())
    np.maximum.at(max_x, active, xx.ravel())
    np.maximum.at(max_y, active, yy.ravel())
    xspan = max_x - min_x + 1
    yspan = max_y - min_y + 1
    lines = (xspan > max(12, int(w * 0.12))) & (yspan <= max(4, int(h * 0.075))) & (xspan > 5 * np.maximum(yspan, 1))
    keep = (sizes >= 2) & ~lines
    keep[0] = False
    out = keep[labels]
    if not out.any():
        return (out, (0, 0, w, h))
    core_y, core_x = np.where(out)
    bbox = (int(core_x.min()), int(core_y.min()), int(core_x.max() + 1), int(core_y.max() + 1))
    grown = ndimage.binary_dilation(out, structure=np.ones((3, 3), dtype=bool), iterations=6)
    gy, gx = np.where(grown)
    bbox = (int(gx.min()), int(gy.min()), int(gx.max() + 1), int(gy.max() + 1))
    return (grown, bbox)

def nearest_fill(src: Image.Image, mask: np.ndarray) -> Image.Image:
    arr = np.array(src.convert('RGBA'), dtype=np.uint8, copy=True)
    if not mask.any():
        return src.convert('RGBA')
    if np.count_nonzero(arr[:, :, 3] < 8) / arr.shape[0] / arr.shape[1] > 0.08:
        arr[mask] = (0, 0, 0, 0)
        return Image.fromarray(arr, 'RGBA')
    _, indices = ndimage.distance_transform_edt(mask, return_indices=True)
    filled = arr[indices[0], indices[1]].copy()
    base_img = Image.fromarray(arr, 'RGBA')
    fill_img = Image.fromarray(filled, 'RGBA').filter(ImageFilter.GaussianBlur(1.5))
    out = np.array(base_img)
    fill = np.array(fill_img)
    out[mask] = fill[mask]
    return Image.fromarray(out, 'RGBA')

def draw_text(src: Image.Image, text: str, name: str) -> tuple[Image.Image, dict]:
    source = src.convert('RGBA')
    mask, bbox = candidate_mask(source, name)
    if not mask.any():
        return (source, {'status': 'empty_mask', 'source_box': bbox})
    clean = nearest_fill(source, mask)
    x0, y0, x1, y1 = bbox
    box_w, box_h = (max(1, x1 - x0), max(1, y1 - y0))
    lines = text.split('\n')
    max_lines = max(1, len(lines))
    hi_res = max(9, min(160, int(min(box_h / max_lines * 1.6, box_w / max(map(len, lines)) * 1.7))))
    font = None
    draw = ImageDraw.Draw(clean)
    for size in range(hi_res, 7, -1):
        f = ImageFont.truetype(str(FONT), size)
        boxes = [f.getbbox(line, stroke_width=1) for line in lines]
        tw = max((b[2] - b[0] for b in boxes))
        th = sum((b[3] - b[1] for b in boxes)) + max_lines * 2
        if tw <= box_w * 0.96 and th <= box_h * 0.92:
            font = f
            break
    if font is None:
        font = ImageFont.truetype(str(FONT), 8)
    boxes = [font.getbbox(line, stroke_width=1) for line in lines]
    heights = [max(1, b[3] - b[1]) for b in boxes]
    total_h = sum(heights) + max(0, len(lines) - 1) * 2
    y = (y0 + y1 - total_h) / 2
    arr = np.asarray(source)
    region = arr[y0:y1, x0:x1]
    bright = region[:, :, 3] > 96
    ink = region[:, :, :3][bright]
    if len(ink):
        lum = ink.max(axis=1)
        ink = ink[lum >= np.percentile(lum, 55)]
        fill = tuple((int(v) for v in np.median(ink, axis=0)))
    else:
        fill = (236, 210, 145)
    if min(fill) < 115:
        fill = (240, 218, 164)
    stroke = max(1, min(3, round(font.size * 0.055)))
    for line, line_box, line_h in zip(lines, boxes, heights):
        width = line_box[2] - line_box[0]
        x = (x0 + x1 - width) / 2 - line_box[0]
        draw.text((x, y - line_box[1]), line, font=font, fill=fill + (255,), stroke_width=stroke, stroke_fill=(38, 27, 18, 235))
        y += line_h + 2
    return (clean, {'status': 'rendered', 'source_box': bbox, 'font_size': font.size, 'fill_rgba': list(fill) + [255], 'stroke': stroke, 'mask_pixels': int(mask.sum())})

def main() -> None:
    PREV.mkdir(parents=True, exist_ok=True)
    carriers = json.loads((WORK / 'build_v011_20261211' / 'ui_sprite_carriers_v013.json').read_text(encoding='utf-8'))
    selected, unresolved, renders = ([], [], [])
    for row in carriers:
        target = ZH.get(row['name'])
        if target is None:
            continue
        src = Image.open(row['preview']).convert('RGBA')
        out, audit = draw_text(src, target, row['name'])
        preview = PREV / f"{row['index']:04}_{row['name']}_zh.png"
        out.save(preview)
        record = {**{k: row[k] for k in ('index', 'member', 'path_id', 'name', 'texture_id', 'rect', 'rotation', 'settings')}, 'source': row['preview'], 'target': target, 'preview': str(preview), 'audit': audit}
        selected.append(record)
        renders.append((row, record))
        if audit['status'] != 'rendered':
            unresolved.append({'index': row['index'], 'name': row['name'], **audit})
    font = ImageFont.truetype(_ptp_config.value('input_a06b27dbb7'), 13)
    for start in range(0, len(renders), 36):
        sheet = Image.new('RGB', (1440, 8 * 145), (43, 46, 53))
        d = ImageDraw.Draw(sheet)
        for j, (row, rec) in enumerate(renders[start:start + 36]):
            x, y = (j % 4 * 360, j // 4 * 145)
            im = Image.open(rec['preview']).convert('RGBA')
            im.thumbnail((345, 112))
            sheet.paste(im, (x + 7, y + 25), im)
            d.text((x + 7, y + 4), f"{row['index']} {row['name']} → {rec['target']}", font=font, fill='white')
        sheet.save(PREV / f'sheet_v015_{start:04}.png')
    (BUILD / 'ui_image_allowlist_v015.json').write_text(json.dumps(selected, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (BUILD / 'ui_image_render_audit_v015.json').write_text(json.dumps({'candidate_count': len(selected), 'unresolved': unresolved}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'rendered': len(selected), 'unresolved': len(unresolved), 'preview': str(PREV)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
