"""Read original GIM/PNG UI textures; inventory and render review sheets."""
import _ptp_source_config_664804aeb3 as _ptp_config
import collections
import csv
import io
import json
from pathlib import Path
import struct
import sys
from hyakki_intake import WORK, REPORT, load_cpk, save_json, sha256, progress
sys.path.insert(0, str(WORK / 'python_deps'))
from PIL import Image, ImageDraw, ImageFont
import numpy as np
ROOT = WORK / 'images_v0_1_1'
AUDIT = REPORT / '图片汉化_v0.1.1'

def parse_gim(data):
    assert data[:12] == b'MIG.00.1PSP\x00'
    blocks = []
    pos = 16
    while pos + 16 <= len(data):
        kind, reserved, size, following, header = struct.unpack_from('<HHIII', data, pos)
        assert reserved == 0 and size >= 16 and (0 < following <= size)
        assert pos + size <= len(data)
        row = {'kind': kind, 'at': pos, 'size': size, 'next': following, 'data': pos + header}
        if kind in (4, 5):
            base = pos + header
            h = struct.unpack_from('<12H', data, base)
            row.update({'format': h[2], 'order': h[3], 'width': h[4], 'height': h[5], 'bpp': h[6], 'pitch_align': h[7], 'height_align': h[8], 'pixels': base + struct.unpack_from('<I', data, base + 28)[0], 'payload_end': base + struct.unpack_from('<I', data, base + 32)[0]})
        blocks.append(row)
        pos += following
    palette = next((r for r in blocks if r['kind'] == 5))
    image = next((r for r in blocks if r['kind'] == 4))
    assert palette['format'] == 3 and palette['order'] == 0 and (palette['bpp'] == 32)
    assert image['format'] in (4, 5) and image['order'] == 0 and (image['bpp'] in (4, 8))
    stride = ((image['width'] * image['bpp'] + 7) // 8 + image['pitch_align'] - 1) // image['pitch_align'] * image['pitch_align']
    assert image['payload_end'] - image['pixels'] == stride * image['height']
    colors = np.frombuffer(data[palette['pixels']:palette['payload_end']], np.uint8).reshape(-1, 4).copy()
    packed = np.frombuffer(data[image['pixels']:image['payload_end']], np.uint8).reshape(image['height'], stride)
    if image['bpp'] == 8:
        indices = packed[:, :image['width']].copy()
    else:
        indices = np.stack((packed & 15, packed >> 4), axis=2).reshape(image['height'], stride * 2)[:, :image['width']].copy()
    pixels = colors[indices]
    return (Image.fromarray(pixels), {'image': image, 'palette': palette, 'blocks': blocks}, colors, indices)

def sheet(rows, name, columns=3, box=(490, 308)):
    font = ImageFont.truetype(_ptp_config.value('input_b27548e161'), 14)
    pages = []
    per_page = columns * 5
    for page, start in enumerate(range(0, len(rows), per_page)):
        subset = rows[start:start + per_page]
        canvas = Image.new('RGB', (columns * box[0], (len(subset) + columns - 1) // columns * box[1]), '#b8c3cc')
        painter = ImageDraw.Draw(canvas)
        for index, row in enumerate(subset):
            image = Image.open(row['png']).convert('RGBA')
            image.thumbnail((box[0] - 10, box[1] - 30))
            x, y = (index % columns * box[0], index // columns * box[1])
            painter.text((x + 5, y + 4), f"{row['id']} {row['name']} {row['width']}×{row['height']}", font=font, fill='black')
            canvas.paste(image, (x + 5, y + 28), image)
        target = AUDIT / 'original_sheets' / f'{name}_{page:02d}.jpg'
        target.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(target, quality=94)
        pages.append(str(target))
    return pages

def main():
    ROOT.mkdir(exist_ok=True)
    AUDIT.mkdir(exist_ok=True)
    cpk = load_cpk().CPK(str(WORK / 'iso_extract/DATA0.cpk'))
    cg_data = cpk.raw(next((e for e in cpk.entries if e['name'] == 'cglist.csv')))
    cg = {name for row in csv.reader(io.StringIO(cg_data.decode('cp932'))) for name in row[1:] if name}
    candidates = []
    excluded = []
    for entry in sorted(cpk.entries, key=lambda r: r['id']):
        number, name = (entry['id'], entry['name'])
        chosen = 133 <= number <= 345 or 3637 <= number <= 4476 or name.endswith('.png')
        if name in cg:
            excluded.append({'id': number, 'name': name, 'reason': 'User excludes CG and its gallery thumbnail'})
            continue
        if not chosen:
            continue
        data = cpk.raw(entry)
        folder = ROOT / 'original' / f'{number:05d}'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(data)
        if data.startswith(b'MIG.00.1PSP\x00'):
            try:
                image, metadata, colors, indices = parse_gim(data)
            except Exception as error:
                raise AssertionError((number, name, str(error))) from error
            fmt = {'format': metadata['image']['format'], 'palette': len(colors), 'bpp': metadata['image']['bpp']}
        elif data.startswith(b'\x89PNG'):
            image = Image.open(io.BytesIO(data)).convert('RGBA')
            fmt = {'format': 'PNG'}
        else:
            raise AssertionError((number, name, data[:16]))
        png = folder / (name + '.png')
        if name.endswith('.png'):
            png = folder / (name + '.preview.png')
        image.save(png)
        category = 'backgrounds' if number < 321 else 'end_labels' if number < 340 else 'effects' if number < 3637 else 'selection_cards' if number < 3775 else 'system' if number < 3924 else 'scenario_thumbnails' if number < 4240 else 'minigame' if number < 4477 else 'png_icons'
        candidates.append({'id': number, 'name': name, 'width': image.width, 'height': image.height, 'source': str(folder / name), 'source_sha256': sha256(data), 'png': str(png), 'category': category, **fmt, 'review': 'pending'})
    cpk.f.close()
    save_json(AUDIT / 'image_candidates.json', candidates)
    save_json(AUDIT / 'protected_cg.json', excluded)
    contacts = {}
    for group in sorted({r['category'] for r in candidates}):
        contacts[group] = sheet([r for r in candidates if r['category'] == group], group)
    save_json(AUDIT / 'contact_sheets.json', contacts)
    progress(f'已解码{len(candidates)}份非CG候选图片并生成分类联系表；按CG清单保护{len(excluded)}个剧情CG/缩略图，开始逐页目视盘点日文文字。')
    print(json.dumps({'candidates': len(candidates), 'groups': dict(collections.Counter((r['category'] for r in candidates))), 'contacts': contacts}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
