"""Build only sparse native-format glyph samples, then decode them for approval.

No LayeredFS or release files are produced. The native original INFO lookup and
per-glyph records remain unchanged for the ten fullwidth sample characters.
"""
import _ptp_source_config_943f422ec3 as _ptp_config
from pathlib import Path
import sys
import json
import hashlib
import math
import struct
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import numpy as np
import yamiiro_cz_font as cz
from candidate_metrics import FONTS
OUT = WORK / 'font_preview_v2'
SAMPLE = '世界生命心音未来少年'
SCALE = 8
FACES = _ptp_config.value('text_mapping_13d3a27d0e')

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def disk_erode(image, radius):
    if radius <= 0:
        return image
    values = np.asarray(image)
    result = values.copy()
    r = math.ceil(radius)
    padded = np.pad(values, r, constant_values=0)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= radius * radius + 1e-06:
                result = np.minimum(result, padded[r + dy:r + dy + values.shape[0], r + dx:r + dx + values.shape[1]])
    return Image.fromarray(result)

def raster(char, size, spec):
    margin = size
    high_size = (size + margin * 2) * SCALE
    canvas = Image.new('L', (high_size, high_size))
    vector_size = round(size * spec['raster_ratio'] * SCALE)
    font = ImageFont.truetype(str(spec['font']), vector_size)
    x = margin * SCALE
    y = (margin + size * spec['baseline_ratio']) * SCALE
    ImageDraw.Draw(canvas).text((x, y), char, font=font, fill=255, anchor='ls', stroke_width=round(size * spec['stroke_ratio'] * SCALE), stroke_fill=255)
    if spec['x_scale'] != 1:
        xscale = spec['x_scale']
        canvas = canvas.transform(canvas.size, Image.Transform.AFFINE, (1 / xscale, 0, margin * SCALE * (1 - 1 / xscale), 0, 1, 0), resample=Image.Resampling.BICUBIC)
    if spec['erode_ratio']:
        canvas = disk_erode(canvas, size * spec['erode_ratio'] * SCALE)
    dx = round(size * spec['x_origin_ratio'] * SCALE)
    box = (margin * SCALE - dx, margin * SCALE, (margin + size) * SCALE - dx, (margin + size) * SCALE)
    bounds = canvas.getbbox()
    outside = None
    if bounds and (not (box[0] <= bounds[0] <= bounds[2] <= box[2] and box[1] <= bounds[1] <= bounds[3] <= box[3])):
        outside = {'char': char, 'bounds': bounds, 'allowed': box}
    mask = canvas.crop(box).resize((size, size), Image.Resampling.LANCZOS)
    return (mask, outside)

def native_run(info_raw, atlas_raw, text):
    """CJK branch of 0x8692c, nominal square display size, default tracking zero."""
    size, cell, count, shape, draw, indexes, metrics = cz.read_info(info_raw)
    prefix, image, _ = cz.read_cz(atlas_raw)
    palette = [struct.unpack_from('<4B', prefix, len(prefix) - 1024 + i * 4) for i in range(256)]
    assert all((rgb[:3] == (255, 255, 255) for rgb in palette))
    alpha = image.point([p[3] for p in palette])
    width = sum((draw[indexes[ord(c)] * 3 + 1] for c in text))
    result = Image.new('L', (width, size + 2))
    pen = 0
    records = []
    for char in text:
        index = indexes[ord(char)]
        assert 0 < index < count
        dx, advance, dy = draw[index * 3:index * 3 + 3]
        assert dx == 0 and advance == size and (dy == 0), (char, dx, advance, dy)
        x = index % 100 * cell + 1
        y = index // 100 * cell + 1
        tile = alpha.crop((x, y, x + advance, y + size))
        result.paste(tile, (pen, dy))
        records.append({'char': char, 'index': index, 'draw': [dx, advance, dy], 'pen': [pen, dy], 'alpha_sha256': sha(tile.tobytes()), 'full_tile_sha256': sha(image.crop((x - 1, y - 1, x - 1 + cell, y - 1 + cell)).tobytes())})
        pen += advance
    return (result, records)

def write_native_sample(face, size):
    original_root = WORK / 'resources/font_switch_1920'
    source_info = cz.member(original_root / 'FONT__INFO.PAK', f'info{size}')
    original_pak = original_root / f'FONT_{face}.PAK'
    entries = cz.pak(original_pak.read_bytes())
    member = next((name for name in entries['names'] if name.endswith(str(size))))
    source_atlas = cz.member(original_pak, member)
    prefix, original_image, chunks = cz.read_cz(source_atlas)
    nominal, cell, count, shape, draw, indexes, _ = cz.read_info(source_info)
    assert nominal == size and cell == size + 1 and (shape == 8)
    palette_alpha = list(prefix[-1021::4])
    assert len(palette_alpha) == 256 and palette_alpha[0] == 0 and (palette_alpha[-1] == 255)
    assert palette_alpha == sorted(palette_alpha)
    quantize = [min(range(256), key=lambda index: abs(palette_alpha[index] - value)) for value in range(256)]
    sparse = Image.new('L', original_image.size)
    failures = []
    for char in SAMPLE:
        mask, outside = raster(char, size, FACES[face])
        if outside:
            failures.append(outside)
        index = indexes[ord(char)]
        x, y = (index % 100 * cell + 1, index // 100 * cell + 1)
        sparse.paste(mask.point(quantize), (x, y))
    assert not failures, (face, size, failures)
    sample_raw = cz.write_cz(prefix, sparse, chunks)
    folder = OUT / 'native_samples' / face
    folder.mkdir(parents=True, exist_ok=True)
    sample_path = folder / f'{member}.cz2'
    sample_path.write_bytes(sample_raw)
    info_path = OUT / 'native_samples' / f'info{size}'
    if info_path.exists():
        assert info_path.read_bytes() == source_info
    else:
        info_path.write_bytes(source_info)
    written_info = info_path.read_bytes()
    written_atlas = sample_path.read_bytes()
    _, reread_image, _ = cz.read_cz(written_atlas)
    assert reread_image.tobytes() == sparse.tobytes()
    original_run, old_records = native_run(source_info, source_atlas, SAMPLE)
    new_run, new_records = native_run(written_info, written_atlas, SAMPLE)
    original_run.save(folder / f'original_{size}_alpha.png')
    new_run.save(folder / f'candidate_{size}_alpha.png')
    return (original_run, new_run, {'face': face, 'size': size, 'cell': cell, 'source_member': member, 'sample_path': str(sample_path), 'sample_sha256': sha(written_atlas), 'source_info_sha256': sha(source_info), 'source_atlas_sha256': sha(source_atlas), 'palette_alpha': palette_alpha, 'original_records': old_records, 'candidate_records': new_records, 'sample_only': True, 'all_other_glyphs_blank_in_sparse_sample': True})

def compose_sheet(runs, size, enlarged=False):
    factor = 2 if enlarged else 1
    image_width = max(1260, 440 + size * len(SAMPLE) * factor + 40)
    line_height = size * factor + 22
    row_height = line_height * 2 + 72
    sheet = Image.new('RGB', (image_width, 130 + 5 * row_height + 75), '#202731')
    d = ImageDraw.Draw(sheet)
    title = ImageFont.truetype(_ptp_config.value('input_87bb38fa60'), 27)
    label = ImageFont.truetype(_ptp_config.value('input_87bb38fa60'), 22)
    small = ImageFont.truetype(_ptp_config.value('input_87bb38fa60'), 18)
    d.text((26, 18), '《闇色の魔珠》原版 / 中文字体十字对比', font=title, fill='white')
    d.text((26, 60), f'统一样本：{SAMPLE}\u3000｜\u3000原生 {size} 档' + ('，2 倍像素放大' if enlarged else '，1:1 像素'), font=label, fill='#bed3e9')
    d.text((26, 94), '原版取自游戏字库；中文取自已写入并回读的 CZ2 小样。静态预览，非游戏截图。', font=small, fill='#b3bbc7')
    for row, face in enumerate(FACES):
        original, candidate = runs[face][size]
        y = 140 + row * row_height
        d.rounded_rectangle((18, y, image_width - 18, y + row_height - 12), radius=10, fill='#2b3440')
        d.text((32, y + 9), f'{row + 1}. ' + FACES[face]['label'], font=label, fill='#e4c993')
        for label_text, mask, row_y in (('原版 ' + face, original, y + 49), ('拟用中文', candidate, y + 49 + line_height)):
            d.text((38, row_y + 7), label_text, font=label, fill='#e5e9ef')
            native_mask = mask.resize((mask.width * factor, mask.height * factor), Image.Resampling.NEAREST)
            sheet.paste('white', (425, row_y, 425 + native_mask.width, row_y + native_mask.height), native_mask)
    d.text((26, sheet.height - 55), '每行连续排 10 字：沿用原版 48/24 单位的全角步长、原字格和透明度；未额外扩大字距。', font=small, fill='#b3bbc7')
    return sheet
if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    cz.load_codec(WORK / 'cz2_codec.dll')
    all_runs = {}
    proofs = []
    for face in FACES:
        all_runs[face] = {}
        for size in (24, 48):
            original, candidate, proof = write_native_sample(face, size)
            all_runs[face][size] = (original, candidate)
            proofs.append(proof)
            print('NATIVE SAMPLE VERIFIED', face, size, flush=True)
    for size, enlarged in ((48, False), (48, True), (24, False)):
        sheet = compose_sheet(all_runs, size, enlarged)
        path = OUT / f"字体对比_{size}px_{('2倍' if enlarged else '原尺寸')}.png"
        sheet.save(path)
    config = {face: {**spec, 'font': str(spec['font']), 'font_sha256': sha(spec['font'].read_bytes())} for face, spec in FACES.items()}
    (OUT / 'font_preview_manifest.json').write_text(json.dumps({'sample': SAMPLE, 'sample_count': len(SAMPLE), 'preview_kind': 'static_native_CZ2_readback', 'runtime_tested': False, 'font_approval_pending': True, 'config': config, 'native_samples': proofs, 'native_evidence': {'loader': '0x7ad30', 'glyph_draw': '0x8692c', 'texture_origin': '+1,+1 inside each atlas cell', 'preview_context': 'nominal-size fullwidth branch, default tracking=0; no claim of complete widget/GPU reproduction'}}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Preview complete', OUT, flush=True)
