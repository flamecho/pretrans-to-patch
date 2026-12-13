"""Reversible, palette-preserving redraw of non-CG interface text.

Original artwork, bitmap-font members and translated scripts stay read-only.
Every edit has an explicit text region; only changed pixels are requantized.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
from functools import lru_cache
import json
from pathlib import Path
import re
import struct
import sys
from hyakki_intake import WORK, REPORT, progress, save_json, sha256
from hyakki_image_inventory import ROOT, AUDIT, parse_gim
sys.path.insert(0, str(WORK / 'python_deps'))
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from fontTools.ttLib import TTFont
FONTS = Path(_ptp_config.value('input_f5a224cb1f'))
ROUND = FONTS / 'LXGW975YuanSC-400W.ttf'
BOLD = FONTS / 'ResourceHanRoundedCN-Bold.ttf'
SERIF = FONTS / 'SourceHanSerifSC-Medium.otf'
SERIF_BOLD = FONTS / 'SourceHanSerifSC-Bold.otf'
BRUSH = Path(_ptp_config.value('input_d6f59330f9'))
OUTPUT = ROOT / 'image_members_story_options'
PREVIEWS = ROOT / 'redrawn_story_options'
BASES = ROOT / 'clean_bases_story_options'
REVIEW = AUDIT / 'redrawn_comparisons_story_options'
ROWS = json.loads((AUDIT / 'image_candidates.json').read_text(encoding='utf-8'))
BY_NAME = {row['name']: row for row in ROWS}

@lru_cache(maxsize=128)
def font_at(path, size):
    return ImageFont.truetype(str(path), size)

def text_bitmap(text, size=18, font=ROUND, fill='#261626', outline='white', stroke=1.2, vertical=False, advance=None):
    """Draw at 8x then downsample once, with natural bearings and shared baseline."""
    scale = 8
    ft = font_at(font, round(size * scale))
    lines = text.split('\n')
    if vertical:
        step = advance or size
        width = int(size + stroke * 2 + 10)
        height = int(step * len(text) + stroke * 2 + 10)
        image = Image.new('RGBA', (width * scale, height * scale))
        draw = ImageDraw.Draw(image)
        for i, character in enumerate(text):
            draw.text(((5 + stroke) * scale, (5 + stroke + i * step) * scale), character, font=ft, fill=fill, stroke_width=round(stroke * scale), stroke_fill=outline, anchor='lt')
    else:
        width = int(max((ft.getlength(line) / scale for line in lines)) + stroke * 2 + 12)
        height = int(len(lines) * (size + 4) + stroke * 2 + 12)
        image = Image.new('RGBA', (width * scale, height * scale))
        draw = ImageDraw.Draw(image)
        for i, line in enumerate(lines):
            draw.text(((5 + stroke) * scale, (5 + stroke + i * (size + 4)) * scale), line, font=ft, fill=fill, stroke_width=round(stroke * scale), stroke_fill=outline, anchor='lt')
    image = image.resize((width, height), Image.Resampling.LANCZOS)
    bbox = image.getchannel('A').getbbox()
    assert bbox is not None, text
    return image.crop(bbox)

def clear_text(image, box, mode='white', pad=2):
    """Restore only old glyph strokes, preserving the surrounding original art."""
    x0, y0, x1, y1 = box
    arr = np.asarray(image).copy()
    crop = arr[y0:y1, x0:x1].copy()
    if mode == 'transparent':
        arr[y0:y1, x0:x1] = 0
        return (Image.fromarray(arr), np.pad(np.ones((y1 - y0, x1 - x0), np.uint8), ((y0, image.height - y1), (x0, image.width - x1))))
    colors = crop[..., :3].astype(np.int16)
    if mode == 'white':
        mask = (colors.min(axis=2) >= 208) & (colors.max(axis=2) - colors.min(axis=2) <= 38)
    elif mode == 'dark':
        mask = colors.max(axis=2) < 130
    elif mode == 'rectangle':
        if y1 - y0 > x1 - x0:
            left = arr[y0:y1, max(0, x0 - 1):x0, :3].astype(np.float32)
            right = arr[y0:y1, x1:min(image.width, x1 + 1), :3].astype(np.float32)
            if not left.size:
                left = right
            if not right.size:
                right = left
            blend = np.linspace(0, 1, x1 - x0, dtype=np.float32)[None, :, None]
            restored = left * (1 - blend) + right * blend
        else:
            top = arr[max(0, y0 - 1):y0, x0:x1, :3].astype(np.float32)
            bottom = arr[y1:min(image.height, y1 + 1), x0:x1, :3].astype(np.float32)
            if not top.size:
                top = bottom
            if not bottom.size:
                bottom = top
            blend = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None, None]
            restored = top * (1 - blend) + bottom * blend
        arr[y0:y1, x0:x1, :3] = np.clip(restored, 0, 255).astype(np.uint8)
        full_mask = np.zeros(arr.shape[:2], np.uint8)
        full_mask[y0:y1, x0:x1] = 255
        return (Image.fromarray(arr), full_mask)
    else:
        raise ValueError(mode)
    mask = mask.astype(np.uint8) * 255
    if pad:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (pad * 2 + 1, pad * 2 + 1)))
    full_mask = np.zeros(arr.shape[:2], np.uint8)
    full_mask[y0:y1, x0:x1] = mask
    restored = cv2.inpaint(arr[..., :3].copy(), full_mask, 3, cv2.INPAINT_NS)
    arr[..., :3][full_mask != 0] = restored[full_mask != 0]
    return (Image.fromarray(arr), full_mask)

def clean_story_option_pair(image):
    """Use the dark unselected card to locate identical lettering in both states.

    The selected card's pale pink background defeats simple white-pixel text
    detection. Both cards carry the same caption at the same local coordinates,
    so detect its white outline once on the dark card and apply that tight mask
    to each state independently. This preserves each card's own artwork and tint.
    """
    pixels = np.asarray(image.convert('RGBA')).copy()
    height, width = pixels.shape[:2]
    assert (width, height) == (220, 232), (width, height)
    x0, x1, y0, y1 = (7, 103, 160, 218)
    crop = pixels[y0:y1, x0:x1, :3].astype(np.int16)
    low = crop.min(axis=2)
    high = crop.max(axis=2)
    seed = ((low >= 205) & (high - low <= 48)).astype(np.uint8)
    count, labels, stats, centers = cv2.connectedComponentsWithStats(seed, 8)
    text_mask = np.zeros_like(seed)
    for component in range(1, count):
        x, y, w, h, area = stats[component]
        cx, cy = centers[component]
        if area < 2 or h < 2 or (not (7 <= cx <= 93 and 0 <= cy <= 55)):
            continue
        if cx > 79 and cy > 45:
            continue
        text_mask[labels == component] = 1
    assert text_mask.any(), 'no caption outline detected on normal option card'
    ys, xs = np.where(text_mask)
    pad = 3
    bx0 = max(4, x0 + int(xs.min()) - pad)
    by0 = max(y0, y0 + int(ys.min()) - pad)
    bx1 = min(106, x0 + int(xs.max()) + 1 + pad)
    by1 = min(214, y0 + int(ys.max()) + 1 + pad)
    rectangle = np.zeros((height, width), np.uint8)
    rectangle[by0:by1, bx0:bx1] = 255
    full_masks = []
    for offset in (0, 110):
        full = np.zeros((height, width), np.uint8)
        full[by0:by1, offset + bx0:offset + bx1] = 255
        full_masks.append(full)
    rgb = pixels[..., :3].copy()
    for mask in full_masks:
        restored = cv2.inpaint(rgb, mask, 4, cv2.INPAINT_TELEA)
        rgb[mask != 0] = restored[mask != 0]
    pixels[..., :3] = rgb
    return (Image.fromarray(pixels), {'mask_source': 'normal_state_white_outline_tight_bounds_transferred_to_both_states', 'mask_pixels_per_state': int((by1 - by0) * (bx1 - bx0)), 'caption_bounds_local': [bx0, by0, bx1, by1], 'states_cleaned': 2, 'artwork_and_state_colors_preserved_outside_text_mask': True})

def put_text(image, text, box, size=18, font=ROUND, fill='#261626', outline='white', stroke=1.1, vertical=False, align='center', advance=None):
    x0, y0, x1, y1 = box
    bitmap = text_bitmap(text, size, font, fill, outline, stroke, vertical, advance)
    scale = min(1.0, (x1 - x0) / bitmap.width, (y1 - y0) / bitmap.height)
    if scale < 1:
        bitmap = bitmap.resize((max(1, round(bitmap.width * scale)), max(1, round(bitmap.height * scale))), Image.Resampling.LANCZOS)
    x = x0 if align == 'left' else x0 + (x1 - x0 - bitmap.width) // 2
    y = y0 + (y1 - y0 - bitmap.height) // 2
    image.alpha_composite(bitmap, (x, y))
    return {'text': text, 'box': list(box), 'font': str(font), 'size': size, 'fit_scale': scale, 'fill': fill, 'outline': outline, 'stroke': stroke, 'vertical': vertical, 'ink_bounds': [x, y, x + bitmap.width, y + bitmap.height]}

def encode_gim(original, edited):
    """Keep palette/header/stride/padding; map changed pixels to native colors."""
    native, metadata, colors, indices = parse_gim(original)
    before = np.asarray(native)
    after = np.asarray(edited)
    changed = np.any(before != after, axis=2)
    new_indices = indices.copy()
    palette = colors.astype(np.float32)
    pal = np.column_stack((palette[:, :3] * palette[:, 3:4] / 255, palette[:, 3]))
    pixels = after[changed].astype(np.float32)
    samples = np.column_stack((pixels[:, :3] * pixels[:, 3:4] / 255, pixels[:, 3]))
    quantized = np.empty(len(samples), np.uint8)
    for start in range(0, len(samples), 4096):
        part = samples[start:start + 4096]
        distances = np.sum((part[:, None] - pal[None]) ** 2, axis=2)
        quantized[start:start + len(part)] = np.argmin(distances, axis=1)
    new_indices[changed] = quantized
    desc = metadata['image']
    stride = (desc['payload_end'] - desc['pixels']) // desc['height']
    output = bytearray(original)
    for y in range(desc['height']):
        pos = desc['pixels'] + y * stride
        if desc['bpp'] == 8:
            output[pos:pos + desc['width']] = new_indices[y].tobytes()
        else:
            for x in range(desc['width']):
                at = pos + x // 2
                output[at] = output[at] & 240 | int(new_indices[y, x]) if x % 2 == 0 else output[at] & 15 | int(new_indices[y, x]) << 4
    back, back_meta, back_colors, back_indices = parse_gim(bytes(output))
    assert metadata == back_meta and np.array_equal(colors, back_colors)
    assert np.array_equal(back_indices[~changed], indices[~changed])
    assert len(output) == len(original)
    start, end = (desc['pixels'], desc['payload_end'])
    assert output[:start] == original[:start] and output[end:] == original[end:]
    return (bytes(output), back, {'changed_pixels': int(changed.sum()), 'palette_unchanged': True, 'geometry_headers_padding_preserved': True, 'pixels_outside_edit_unchanged': True})

def finish(name, edited, labels, source_text):
    row = BY_NAME[name]
    source = Path(row['source']).read_bytes()
    assert sha256(source) == row['source_sha256']
    if source.startswith(b'MIG.00.1PSP\x00'):
        blob, actual, proof = encode_gim(source, edited)
    else:
        import io
        buffer = io.BytesIO()
        edited.save(buffer, format='PNG')
        blob, actual, proof = (buffer.getvalue(), edited, {'format': 'PNG'})
    target = OUTPUT / f"{row['id']:05d}" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(blob)
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    preview = PREVIEWS / (name + '.png')
    actual.save(preview)
    return {'id': row['id'], 'name': name, 'source_text': source_text, 'source_sha256': sha256(source), 'output_sha256': sha256(blob), 'path': str(target), 'preview': str(preview), 'labels': labels, **proof, 'translation_provenance': 'Direct model translation of source image; frozen native character names reused.', 'runtime_tested': False, 'visual_review': 'pending'}
SELECTIONS = _ptp_config.value('selections_3d2b179e74')
UI_SOURCES = _ptp_config.value('ui_sources_f4e5cc2e58')
UI_TARGETS = _ptp_config.value('ui_targets_90871a15e4')
assert len(UI_SOURCES) == len(UI_TARGETS) == 59

def selection_translation(name):
    number = re.fullmatch('sel_(\\d+)', name)
    if number:
        return SELECTIONS[int(number[1])]
    number = re.fullmatch('sel_ui(\\d+)', name)
    if number:
        i = int(number[1]) - 1
        return (UI_SOURCES[i], UI_TARGETS[i])
    cases = _ptp_config.value('cases_71a69e4e9a')
    for prefix, pair in cases.items():
        if name.startswith('sel_' + prefix):
            if name == 'sel_hibi05':
                return ('頬', '脸颊')
            if name == 'sel_hibi06':
                return ('胸', '胸口')
            if name == 'sel_hibi07':
                return ('脇腹', '侧腹')
            return pair
    return None

def draw_selections():
    results = []
    referenced = set()
    for script in (WORK / 'cpk_extract').glob('*.ks'):
        source_text = script.read_bytes().decode('cp932')
        referenced.update(re.findall('\\[select\\s+name="([^"/]+)\\.png"', source_text, re.I))
    for row in ROWS:
        if row['name'] not in referenced:
            continue
        pair = selection_translation(row['name'])
        if pair is None:
            raise AssertionError((row['name'], 'missing story option wording'))
        if pair[0] == pair[1]:
            continue
        old, text = pair
        image = Image.open(row['png']).convert('RGBA')
        image, clean_proof = clean_story_option_pair(image)
        labels = []
        for offset in (0, 110):
            labels.append(put_text(image, text, (offset + 12, 176, offset + 101, 208), size=19, font=BOLD, fill='#291b28', outline='#fff9f2', stroke=1.3))
        result = finish(row['name'], image, labels, old)
        result['cleanup'] = clean_proof
        result['scope'] = 'story_option_image'
        results.append(result)
    return results
PROMPTS = _ptp_config.value('prompts_5032fbb79f')

def draw_prompts():
    results = []
    for name, (old, text) in PROMPTS.items():
        row = BY_NAME[name]
        image = Image.open(row['png']).convert('RGBA')
        image, mask = clear_text(image, (10, 10, 332, 62), 'white', 2)
        label = put_text(image, text, (16, 12, 326, 62), size=17 if '\n' in text else 19, font=BOLD, fill='#272028', outline='#fff9f2', stroke=1.4)
        results.append(finish(name, image, [label], old))
    return results

def edit_label(name, text, box, old='', clear_mode='white', clear_box=None, size=18, font=ROUND, fill='#261626', outline='white', stroke=1.1, vertical=False, pad=2, align='center', advance=None):
    row = BY_NAME[name]
    image = Image.open(row['png']).convert('RGBA')
    image, mask = clear_text(image, clear_box or box, clear_mode, pad)
    label = put_text(image, text, box, size, font, fill, outline, stroke, vertical, align, advance)
    return finish(name, image, [label], old)

def draw_system():
    results = []
    for name, old, text in (('yesno_dialog_btn_n', 'いいえ', '否'), ('yesno_dialog_btn_y', 'はい', '是')):
        image = Image.open(BY_NAME[name]['png']).convert('RGBA')
        labels = []
        for offset in (0, 59):
            image, mask = clear_text(image, (offset + 3, 1, offset + 55, 21), 'white', 1)
            labels.append(put_text(image, text, (offset + 4, 2, offset + 53, 21), 17, BOLD, '#302232', 'white', 1.3))
        results.append(finish(name, image, labels, old))
    titles = _ptp_config.value('titles_a2bb17612d')
    for index, (old, text) in enumerate(titles):
        name = f'title_{index}'
        image = Image.open(BY_NAME[name]['png']).convert('RGBA')
        labels = []
        old_width = min(182, len(old) * 14 + 6)
        for offset in (0, 203):
            center = offset + 101
            image, mask = clear_text(image, (center - old_width // 2, 12, center + (old_width + 1) // 2, 31), 'rectangle', 0)
            labels.append(put_text(image, text, (offset + 15, 12, offset + 190, 30), 14, SERIF, '#272c22' if offset == 0 else '#236c35', '#ffffee' if offset == 0 else '#ffe27b', 0.7))
        results.append(finish(name, image, labels, old))
    buttons = _ptp_config.value('buttons_d02a626e03')
    for number, (old, text) in buttons.items():
        name = f'sys_btn{number}'
        image = Image.open(BY_NAME[name]['png']).convert('RGBA')
        labels = []
        for offset in (0, 35):
            image, mask = clear_text(image, (offset + 6, 27, offset + 30, 155), 'rectangle', 0)
            labels.append(put_text(image, text, (offset + 7, 28, offset + 30, 153), 17, BOLD, '#20291e' if offset == 0 else '#e4f4e8', '#fffff4' if offset == 0 else '#62849d', 1.0, True))
        results.append(finish(name, image, labels, old))
    for number, old, text in ((1, '屋上', '屋顶'), (2, '中庭', '中庭'), (3, '廊下', '走廊'), (4, '校庭', '操场'), (5, '理科室', '理科室'), (6, '教室', '教室'), (7, '裏庭', '后院')):
        if old == text:
            continue
        name = f'map_btn_r{number}'
        results.append(edit_label(name, text, (105, 12, 143, 70), old, 'white', (108, 10, 139, 73), 21, BOLD, '#101317', 'white', 1.3, True, 2))
    names = _ptp_config.value('names_97ddbb2e7e')
    for suffix, (old, text) in names.items():
        if old == text:
            continue
        name = 'sys_vname_' + suffix
        image = Image.open(BY_NAME[name]['png']).convert('RGBA')
        labels = []
        for offset in (0, 19):
            image, mask = clear_text(image, (offset + 2, 20, offset + 18, 87), 'transparent', 0)
            split = 3 if suffix == 'asu' else 2 if suffix in ('hib', 'kan', 'miya', 'tatu', 'tobi', 'uba') else 1
            labeltext = text[:split] + ' ' + text[split:] if len(text) > split else text
            labels.append(put_text(image, labeltext, (offset + 3, 21, offset + 16, 85), 10, SERIF, '#382a18', '#fff0b6', 0.8, True, advance=10))
        results.append(finish(name, image, labels, old))
    results.append(edit_label('sys_head_option', '选项设置', (119, 8, 297, 40), 'オプション', 'white', (121, 8, 296, 42), 28, BOLD, '#352325', '#fff7dc', 1.5))
    for name, old, text, box in (('nowloading', 'Now Loading...', '读取中……', (0, 0, 124, 25)), ('sys_volume_se', '効果音', '音效', (0, 24, 46, 90)), ('sys_volume_system', 'システム', '系统', (0, 24, 46, 90))):
        if name == 'nowloading':
            results.append(edit_label(name, text, box, old, 'transparent', box, 16, BOLD, 'white', '#282126', 0.8))
        else:
            image = Image.open(BY_NAME[name]['png']).convert('RGBA')
            labels = []
            for offset in (0, 23):
                image, mask = clear_text(image, (offset, 24, offset + 23, 90), 'transparent', 0)
                labels.append(put_text(image, text, (offset + 3, 26, offset + 20, 87), 14, SERIF, '#302419', '#ffecaa', 0.7, True))
            results.append(finish(name, image, labels, old))
    return results

def draw_gallery():
    results = []
    native_names = {r['address']: r for r in json.loads((REPORT / 'native_ui_translation_inventory.json').read_text(encoding='utf-8'))}
    addresses = {'hib': 1295860, 'kan': 1295916, 'miya': 1295804, 'tatu': 1295828, 'tuba': 1295884}
    names = {key: (native_names[address]['text'].replace('\u3000', ' '), native_names[address]['translation'].replace('\u3000', ' ')) for key, address in addresses.items()}
    names.update({'oth': ('他', '其他'), 'kan': ('寒澤 流', names['kan'][1])})
    for suffix, (old, text) in names.items():
        name = 'cgm_chhead_' + suffix
        image = Image.open(BY_NAME[name]['png']).convert('RGBA')
        image, mask = clear_text(image, (24, 7, 150, 42), 'white', 2)
        image, mask = clear_text(image, (160, 9, 226, 39), 'white', 2)
        labels = [put_text(image, text, (26, 9, 147, 40), 28, BOLD, '#8e451b', '#fff6df', 1.7), put_text(image, '完成率', (161, 11, 225, 38), 23, BOLD, '#8e451b', '#fff6df', 1.7)]
        results.append(finish(name, image, labels, old + ' 達成率'))
    for name, old, text in (('cgm_head_cg', 'ＣＧ鑑賞', 'CG鉴赏'), ('cgm_head_memory', 'シーン回想', '场景回想')):
        image = Image.open(BY_NAME[name]['png']).convert('RGBA')
        image, mask = clear_text(image, (22, 6, 150, 44), 'white', 2)
        image, mask = clear_text(image, (160, 8, 226, 41), 'white', 2)
        labels = [put_text(image, text, (25, 8, 148, 42), 28, BOLD, '#8e451b', '#fff6df', 1.7), put_text(image, '完成率', (160, 11, 226, 38), 23, BOLD, '#8e451b', '#fff6df', 1.7)]
        results.append(finish(name, image, labels, old + ' 達成率'))
    suffixes = {'hib': 'hib', 'kan': 'kan', 'kyo': 'hib', 'miya': 'miya', 'oth': 'oth', 'ryu': 'tatu', 'tatu': 'tatu', 'tuba': 'tuba'}
    for name_prefix in ('cgm_chicon_', 'mg_chicon_'):
        for suffix, key in suffixes.items():
            name = name_prefix + suffix
            if name not in BY_NAME:
                continue
            old, text = names[key]
            if old == text:
                continue
            image = Image.open(BY_NAME[name]['png']).convert('RGBA')
            labels = []
            frames = [(0, 0), (0, 106)] if image.height > image.width else [(0, 0), (106, 0)]
            for ox, oy in frames:
                image, mask = clear_text(image, (ox + 13, oy + 22, ox + 29, oy + 84), 'dark', 1)
                labeltext = text.replace(' ', ' ')
                labels.append(put_text(image, labeltext, (ox + 13, oy + 22, ox + 29, oy + 84), 12, SERIF, '#292620', '#fff7dc', 0.25, True, advance=12))
            results.append(finish(name, image, labels, old))
    return results

def draw_option_plates():
    layouts = _ptp_config.value('layouts_1381d413e2')
    results = []
    for suffix, (old, text, options) in layouts.items():
        name = 'sys_plate_' + suffix
        row = BY_NAME[name]
        image = Image.open(row['png']).convert('RGBA')
        half = image.width // 2
        hx = half - 33
        labels = []
        for offset in (0, half):
            hbox = (offset + hx, 75, offset + half - 7, min(268, 77 + max(2, len(old)) * 21))
            if old != text:
                image, mask = clear_text(image, hbox, 'rectangle', 0)
                labels.append(put_text(image, text, hbox, 20, SERIF_BOLD, '#302a1c' if offset == 0 else '#963711', '#fff7d4', 0.7, True))
            for source, target, box in options:
                if source == target:
                    continue
                x0, y0, x1, y1 = box
                usebox = (offset + x0, y0, offset + x1, y1)
                image, mask = clear_text(image, usebox, 'rectangle', 0)
                labels.append(put_text(image, target, usebox, 14, SERIF, '#292314', '#fff3c6', 0.4, True))
        if labels:
            results.append(finish(name, image, labels, old + ' / ' + ' / '.join((o[0] for o in options))))
    return results

def comparison_sheets(results, prefix):
    label = ImageFont.truetype(_ptp_config.value('input_ec0e6ec554'), 15)
    REVIEW.mkdir(parents=True, exist_ok=True)
    pages = []
    for start in range(0, len(results), 12):
        subset = results[start:start + 12]
        canvas = Image.new('RGB', (1240, (len(subset) + 2) // 3 * 330), '#bac5cd')
        painter = ImageDraw.Draw(canvas)
        for i, row in enumerate(subset):
            x, y = (i % 3 * 413, i // 3 * 330)
            painter.text((x + 5, y + 3), f"{row['id']} {row['name']}", font=label, fill='black')
            original = Image.open(BY_NAME[row['name']]['png']).convert('RGBA')
            target = Image.open(row['preview']).convert('RGBA')
            if original.height > 180 and original.width < 250:
                factor = min(1, 195 / original.width)
                for off, img in ((0, original), (205, target)):
                    img = img.resize((round(img.width * factor), round(img.height * factor)), Image.Resampling.LANCZOS)
                    canvas.paste(img, (x + off + 4, y + 35), img)
            else:
                for off, img in ((0, original), (140, target)):
                    img.thumbnail((400, 130))
                    canvas.paste(img, (x + 4, y + 35 + off), img)
        target = REVIEW / f'{prefix}_{start // 12:02d}.png'
        canvas.save(target)
        pages.append(str(target))
    return pages

def main():
    BASES.mkdir(parents=True, exist_ok=True)
    clean = []
    story_option_names = set()
    for script in (WORK / 'cpk_extract').glob('*.ks'):
        source_text = script.read_bytes().decode('cp932')
        story_option_names.update(re.findall('\\[select\\s+name="([^"/]+)\\.png"', source_text, re.I))
    assert len(story_option_names) == 137, len(story_option_names)
    for row in ROWS:
        if row['name'] not in story_option_names:
            continue
        image = Image.open(row['png']).convert('RGBA')
        assert image.size == (220, 232), (row['name'], image.size)
        clean_image, clean_proof = clean_story_option_pair(image)
        target = BASES / (row['name'] + '.png')
        clean_image.save(target)
        clean.append({'id': row['id'], 'name': row['name'], 'clean_base': str(target), 'original_sha256': row['source_sha256'], 'status': 'clean-base-only; no Chinese text rendered', **clean_proof})
    save_json(AUDIT / 'clean_bases_story_options.json', clean)
    visual = []
    clean_rows = [row for row in ROWS if row['name'] in {item['name'] for item in clean}]
    for row in clean_rows:
        im = Image.open(BASES / (row['name'] + '.png')).convert('RGBA')
        out = PREVIEWS / (row['name'] + '_clean.png')
        out.parent.mkdir(parents=True, exist_ok=True)
        im.resize((im.width * 2, im.height * 2), Image.Resampling.NEAREST).save(out)
        visual.append({'id': row['id'], 'name': row['name'], 'preview': str(out)})
    pages = comparison_sheets([{**row, 'preview': str(PREVIEWS / (row['name'] + '_clean.png'))} for row in clean_rows], 'clean')
    save_json(AUDIT / 'clean_sheets_story_options.json', pages)
    redrawn = draw_selections()
    redraw_pages = comparison_sheets(redrawn, 'story_choices')
    save_json(AUDIT / 'story_choice_redraw_manifest.json', redrawn)
    save_json(AUDIT / 'story_choice_redraw_sheets.json', redraw_pages)
    progress(f"{_ptp_config.value('text_data_77f3c06457')}")
    print(json.dumps({'clean_bases': len(clean), 'redrawn_options': len(redrawn), 'clean_review_sheets': pages, 'redraw_review_sheets': redraw_pages}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
