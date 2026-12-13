"""Translate transparent, text-only UI sprites and patch only their BC3 blocks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from continue_native_v011 import *
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
from UnityPy.export.Texture2DConverter import get_image_from_texture2d, image_to_texture2d, parse_image_data
from UnityPy.helpers import TextureSwizzler
from UnityPy.helpers.ResourceReader import get_resource_data
from UnityPy.streams import EndianBinaryReader
BUILD14 = WORK / 'build_v014_20261211'
DELTA = BUILD14 / 'ui_image_delta'
PREV = BUILD14 / 'ui_image_preview'
FONT = Path(_ptp_config.value('input_8d710af041'))
ZH = _ptp_config.value('zh_19dcf422f9')
ENDING = _ptp_config.value('ending_30919d2a58')
ZH.update(ENDING)

def should_text_only(obj, img):
    name = obj['name']
    if name not in ZH:
        return False
    if name.startswith('SH20_tab_btn_') or name.startswith('SH05_item_'):
        return False
    alpha = img.getchannel('A')
    pix = np.asarray(alpha)
    transparent = float(np.count_nonzero(pix == 0)) / pix.size
    if transparent < 0.24:
        return False
    return True

def fit_draw(src, text):
    w, h = src.size
    arr = np.asarray(src.convert('RGBA'))
    alpha = arr[:, :, 3]
    ys, xs = np.where(alpha > 32)
    if len(xs) == 0:
        return src
    l = max(0, int(xs.min()))
    r = min(w, int(xs.max()) + 1)
    t = max(0, int(ys.min()))
    b = min(h, int(ys.max()) + 1)
    preserve = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(preserve)
    for yy in range(h):
        row = alpha[yy] > 180
        padded = np.pad(row.astype(np.int8), (1, 1))
        starts = np.flatnonzero(np.diff(padded) == 1)
        ends = np.flatnonzero(np.diff(padded) == -1)
        if len(starts) and int((ends - starts).max()) > w * 0.58:
            first = int(starts[np.argmax(ends - starts)])
            last = int(ends[np.argmax(ends - starts)] - 1)
            pd.line((first, yy, last, yy), fill=(238, 205, 117, 165), width=1)
    clean = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    clean.alpha_composite(preserve)
    lo = max(9, min(128, int((b - t) * 0.5)))
    font = None
    for size in range(lo, 7, -1):
        f = ImageFont.truetype(str(FONT), size)
        box = f.getbbox(text, stroke_width=0)
        tw = box[2] - box[0]
        th = box[3] - box[1]
        if tw <= max(12, (r - l) * 0.96) and th <= max(10, (b - t) * 0.78):
            font = f
            break
    if font is None:
        font = ImageFont.truetype(str(FONT), 9)
    box = font.getbbox(text)
    tw = box[2] - box[0]
    th = box[3] - box[1]
    x = (w - tw) / 2 - box[0]
    y = (h - th) / 2 - box[1]
    mask = Image.new('L', (w, h))
    d = ImageDraw.Draw(mask)
    d.text((x, y), text, font=font, fill=255, stroke_width=1, stroke_fill=255)
    glow = mask.filter(ImageFilter.GaussianBlur(max(1, round(font.size * 0.07))))
    color = (240, 218, 164, 255) if not any((s in src.info.get('name', '').lower() for s in ('off', 'gray', 'grayout'))) else (180, 162, 116, 255)
    bright = arr[:, :, 3] > 220
    lum = arr[:, :, :3].mean(axis=2)
    choose = bright & (lum > 155)
    if choose.any():
        rgb = np.median(arr[:, :, :3][choose], axis=0)
        color = tuple((int(v) for v in rgb)) + (255,)
    glow_layer = Image.new('RGBA', (w, h), (202, 148, 46, 0))
    glow_layer.putalpha(glow.point(lambda v: int(v * 0.34)))
    clean.alpha_composite(glow_layer)
    d = ImageDraw.Draw(clean)
    stroke = 1
    d.text((x, y), text, font=font, fill=color, stroke_width=stroke, stroke_fill=(37, 25, 10, 230))
    return clean

def source_paths():
    return [f'Data/sharedassets{i}.assets' for i in range(2, 18)]

def render_only():
    data = json.loads((BUILD11 / 'ui_sprite_carriers_v013.json').read_text(encoding='utf-8'))
    PREV.mkdir(parents=True, exist_ok=True)
    selected = []
    skipped = []
    for r in data:
        text = ZH.get(r['name'])
        if not text:
            continue
        src = Image.open(r['preview']).convert('RGBA')
        if not should_text_only(r, src):
            skipped.append({'index': r['index'], 'name': r['name'], 'transparent': float(np.asarray(src.getchannel('A')).mean() / 255)})
            continue
        src.info['name'] = r['name']
        new = fit_draw(src, text)
        new.save(PREV / f"{r['index']:04}_{r['name']}_zh.png")
        selected.append({'index': r['index'], 'member': r['member'], 'path_id': r['path_id'], 'name': r['name'], 'source': str(r['preview']), 'target': text, 'preview': str(PREV / f"{r['index']:04}_{r['name']}_zh.png"), 'texture_id': r['texture_id'], 'rect': r['rect'], 'rotation': r['rotation'], 'settings': r['settings']})
    save_json(BUILD14 / 'ui_image_allowlist_v014.json', selected)
    save_json(BUILD14 / 'ui_image_skipped_v014.json', skipped)
    font = ImageFont.truetype(_ptp_config.value('input_6e7df064bf'), 14)
    for start in range(0, len(selected), 24):
        sheet = Image.new('RGB', (1200, 6 * 150), (43, 46, 53))
        d = ImageDraw.Draw(sheet)
        for j, r in enumerate(selected[start:start + 24]):
            x = j % 3 * 400
            y = j // 3 * 150
            im = Image.open(r['preview']).convert('RGBA')
            im.thumbnail((380, 110))
            sheet.paste(im, (x + 8, y + 27), im)
            d.text((x + 8, y + 5), f"{r['index']} {r['name']} → {r['target']}", font=font, fill='white')
        sheet.save(PREV / f'sheet_{start:04}.png')
    print('Prepared', len(selected), 'standalone text sprites; composite assets skipped', len(skipped))

def main():
    render_only()
if __name__ == '__main__':
    main()
