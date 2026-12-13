"""Bake only ten samples per native DDS atlas; never write the patch ZIP."""
from __future__ import annotations
import _ptp_source_config_b7539fcd08 as _ptp_config
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import statistics
import struct
import PIL
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
from fontTools.ttLib import TTFont
WORK = Path(_ptp_config.value('input_a507694ca0'))
SHARED = Path(_ptp_config.value('input_179b03bc8e'))
REPORT = Path(_ptp_config.value('input_15328da4d4'))
PREVIEWS = REPORT / 'previews'
SAMPLES = '人心山水木金日月空花'
SCALE = 4
ATLAS_SIZE = 8192
PROFILES = [{'id': 'dialogue', 'map': 'KERNING.BIN', 'atlas': 'FONT.DDS', 'cell': 72, 'label': '普通正文 / 常规字库', 'font': 'SourceHanSerifSC-Regular.otf', 'weight': 400, 'face_zh': '思源宋体 Regular 400', 'outline_radius': 3.5, 'outline_rgb': [41, 20, 24], 'embolden_radius': 0}, {'id': 'entry', 'map': 'KERNING_ENTRY.BIN', 'atlas': 'FONT_ENTRY.DDS', 'cell': 88, 'label': '履历 / ENTRY 字库', 'font': 'LXGWWenKai-Regular.ttf', 'weight': 400, 'face_zh': '霞鹜文楷 Regular 400', 'outline_radius': 3.0, 'outline_rgb': [139, 48, 49], 'embolden_radius': 0}, {'id': 'name', 'map': 'KERNING_NAME.BIN', 'atlas': 'FONT_NAME.DDS', 'cell': 88, 'label': '名札字库', 'font': 'SourceHanSerifSC-Heavy.otf', 'weight': 900, 'face_zh': '思源宋体 Heavy 900', 'outline_radius': 0.0, 'outline_rgb': [255, 255, 255], 'embolden_radius': 0}, {'id': 'name_white', 'map': 'KERNING_NAME_W.BIN', 'atlas': 'FONT_NAME_W.DDS', 'cell': 88, 'label': '名札 W / 加粗白色遮罩', 'font': 'SourceHanSerifSC-Heavy.otf', 'weight': 900, 'face_zh': '思源宋体 Heavy 900 + 白色扩张', 'outline_radius': 0.0, 'outline_rgb': [255, 255, 255], 'embolden_radius': 4}]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def key(c):
    encoded = c.encode('utf-8')
    assert len(encoded) <= 3
    return int.from_bytes(encoded.ljust(3, b'\x00'), 'big')

def read_rows(path):
    data = path.read_bytes()
    count = struct.unpack_from('<I', data)[0]
    assert len(data) == 4 + 28 * count
    rows = [data[4 + n * 28:4 + (n + 1) * 28] for n in range(count)]
    keys = [struct.unpack_from('<I', row)[0] for row in rows]
    assert keys == sorted(keys)
    return dict(zip(keys, rows, strict=True))

def rectangle(row):
    return tuple((round(value * ATLAS_SIZE) for value in struct.unpack_from('<4f', row, 12)))

def fill_mask(tile):
    mask = Image.new('L', tile.size)
    mask.putdata([a if min(r, g, b) >= 180 else 0 for r, g, b, a in tile.getdata()])
    return mask

def bbox(mask, threshold=128):
    return mask.point(lambda v: 255 if v >= threshold else 0).getbbox()

def dilate(mask, radius):
    """Rounded dilation, in oversampled pixels, with no per-glyph placement."""
    radius = round(radius)
    if radius <= 0:
        return mask
    from PIL import ImageChops
    result = mask.copy()
    for y in range(-radius, radius + 1):
        x = math.floor(math.sqrt(max(0, radius * radius - y * y)))
        shifted = Image.new('L', mask.size)
        shifted.paste(mask, (0, y))
        if x:
            shifted = shifted.filter(ImageFilter.MaxFilter(2 * x + 1))
        result = ImageChops.lighter(result, shifted)
    return result

def raster(font_path, cell, em, x, baseline, outline, rgb, embolden=0):
    font = ImageFont.truetype(str(font_path), round(em * SCALE))
    pad = 40
    result = {}
    for c in SAMPLES:
        fill = Image.new('L', ((cell + 2 * pad) * SCALE,) * 2)
        ImageDraw.Draw(fill).text(((pad + x) * SCALE, (pad + baseline) * SCALE), c, font=font, fill=255, anchor='ls', stroke_width=round(embolden * SCALE), stroke_fill=255)
        if outline:
            edge = Image.new('L', fill.size)
            ImageDraw.Draw(edge).text(((pad + x) * SCALE, (pad + baseline) * SCALE), c, font=font, fill=255, anchor='ls', stroke_width=round((outline + embolden) * SCALE), stroke_fill=255)
        else:
            edge = fill
        padded = Image.new('RGBA', fill.size)
        if outline:
            padded = Image.new('RGBA', fill.size, (*rgb, 255))
            padded.putalpha(edge)
        white = Image.new('RGBA', fill.size, 'white')
        white.putalpha(fill)
        padded = Image.alpha_composite(padded, white)
        full = padded.resize((cell + pad * 2,) * 2, Image.Resampling.LANCZOS)
        full_fill = fill.resize(full.size, Image.Resampling.LANCZOS)
        alpha_box = bbox(full.getchannel('A'), 8)
        assert alpha_box is not None
        allowed = (pad, pad, pad + cell, pad + cell)
        assert all((a >= b if i < 2 else a <= b for i, (a, b) in enumerate(zip(alpha_box, allowed)))), (c, alpha_box, allowed)
        result[c] = (full.crop(allowed), full_fill.crop(allowed))
    return result

def calibrate(profile, originals):
    cell = profile['cell']
    target = {c: bbox(fill_mask(originals[c])) for c in SAMPLES}
    font_path = SHARED / profile['font']
    best = None
    for em in range(36, 85):
        font = ImageFont.truetype(str(font_path), em)
        boxes = {}
        for c in SAMPLES:
            mask = Image.new('L', (256, 256))
            ImageDraw.Draw(mask).text((64, 128), c, font=font, fill=255, anchor='ls')
            box = bbox(mask)
            boxes[c] = (box[0] - 64, box[1] - 128, box[2] - 64, box[3] - 128)
        score = statistics.mean((abs(boxes[c][2] - boxes[c][0] - (target[c][2] - target[c][0])) + 1.7 * abs(boxes[c][3] - boxes[c][1] - (target[c][3] - target[c][1])) for c in SAMPLES))
        x = round(statistics.median(((target[c][0] + target[c][2] - boxes[c][0] - boxes[c][2]) / 2 for c in SAMPLES)), 2)
        baseline = round(statistics.median(((target[c][1] + target[c][3] - boxes[c][1] - boxes[c][3]) / 2 for c in SAMPLES)), 2)
        margin = profile['outline_radius'] + profile['embolden_radius']
        if profile['id'] == 'name':
            margin = 4
        left = min((v[0] for v in boxes.values())) + x - margin
        right = max((v[2] for v in boxes.values())) + x + margin
        top = min((v[1] for v in boxes.values())) + baseline - margin
        bottom = max((v[3] for v in boxes.values())) + baseline + margin
        if left < 2 or top < 2 or right > cell - 2 or (bottom > cell - 2):
            continue
        if best is None or score < best[0]:
            best = (score, em, x, baseline)
    assert best is not None, profile
    return {'em': best[1], 'x': best[2], 'baseline': best[3], 'optical_bbox_error': best[0]}

def bc3_tile(image):
    pixels = image.load()
    output = bytearray()

    def pack565(rgb):
        r, g, b = rgb
        return (r * 31 + 127) // 255 << 11 | (g * 63 + 127) // 255 << 5 | (b * 31 + 127) // 255

    def unpack565(color):
        r, g, b = (color >> 11, color >> 5 & 63, color & 31)
        return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)
    for by in range(0, image.height, 4):
        for bx in range(0, image.width, 4):
            block = [pixels[bx + n % 4, by + n // 4] for n in range(16)]
            a0 = max((v[3] for v in block))
            a1 = min((v[3] for v in block))
            if a0 == a1:
                a1 = 1 if a0 == 0 else 0
            palette = [a0, a1]
            if a0 > a1:
                palette += [((7 - n) * a0 + n * a1) // 7 for n in range(1, 7)]
            else:
                palette += [((5 - n) * a0 + n * a1) // 5 for n in range(1, 5)] + [0, 255]
            alpha_bits = 0
            for n, value in enumerate(block):
                code = min(range(8), key=lambda k: abs(palette[k] - value[3]))
                alpha_bits |= code << n * 3
            output += bytes((a0, a1)) + alpha_bits.to_bytes(6, 'little')
            visible = [v[:3] for v in block if v[3] > 16]
            if visible:
                lo = min(visible, key=lambda v: 299 * v[0] + 587 * v[1] + 114 * v[2])
                hi = max(visible, key=lambda v: 299 * v[0] + 587 * v[1] + 114 * v[2])
            else:
                lo = hi = (0, 0, 0)
            c0, c1 = (pack565(hi), pack565(lo))
            if c0 <= c1:
                if c1 < 65535:
                    c0 = c1 + 1
                else:
                    c1 = c0 - 1
            colors = [unpack565(c0), unpack565(c1)]
            colors += [tuple(((2 * a + b) // 3 for a, b in zip(colors[0], colors[1]))), tuple(((a + 2 * b) // 3 for a, b in zip(colors[0], colors[1])))]
            color_bits = 0
            for n, value in enumerate(block):
                code = min(range(4), key=lambda k: sum(((a - b) ** 2 for a, b in zip(colors[k], value[:3]))))
                color_bits |= code << n * 2
            output += struct.pack('<HHI', c0, c1, color_bits)
    assert len(output) == image.width * image.height
    return output

def decode_bc3_tile(blocks, width, height):
    """Independent BC3 decoder, validating the bytes used by the native atlas."""
    result = bytearray(width * height * 4)

    def rgb565(value):
        return ((value >> 11) * 255 // 31, (value >> 5 & 63) * 255 // 63, (value & 31) * 255 // 31)
    for by in range(0, height, 4):
        for bx in range(0, width, 4):
            offset = (by // 4 * (width // 4) + bx // 4) * 16
            block = blocks[offset:offset + 16]
            a0, a1 = block[:2]
            alpha = [a0, a1]
            if a0 > a1:
                alpha += [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
            else:
                alpha += [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
            a_codes = int.from_bytes(block[2:8], 'little')
            c0, c1, codes = struct.unpack_from('<HHI', block, 8)
            colors = [rgb565(c0), rgb565(c1)]
            colors += [tuple(((2 * x + y) // 3 for x, y in zip(colors[0], colors[1]))), tuple(((x + 2 * y) // 3 for x, y in zip(colors[0], colors[1])))]
            for pixel in range(16):
                out = ((by + pixel // 4) * width + bx + pixel % 4) * 4
                color = colors[codes >> 2 * pixel & 3]
                result[out:out + 4] = bytes((*color, alpha[a_codes >> 3 * pixel & 7]))
    return Image.frombytes('RGBA', (width, height), bytes(result))

def patch_atlas(original, profile, rows, tiles):
    output = bytearray(original)
    ranges = []
    tile_hashes = {}
    for c in SAMPLES:
        rect = rectangle(rows[key(c)])
        x0, y0, x1, y1 = rect
        assert (x1 - x0, y1 - y0) == (profile['cell'],) * 2
        assert all((v % 4 == 0 for v in rect)), rect
        compressed = bc3_tile(tiles[c][0])
        row_size = (x1 - x0) * 4
        for row in range((y1 - y0) // 4):
            offset = 128 + ((y0 // 4 + row) * (ATLAS_SIZE // 4) + x0 // 4) * 16
            assert len(compressed[row * row_size:(row + 1) * row_size]) == row_size
            output[offset:offset + row_size] = compressed[row * row_size:(row + 1) * row_size]
            ranges.append((offset, offset + row_size))
        tile_hashes[c] = sha(compressed)
    previous_end = 0
    for start, end in sorted(ranges):
        assert start >= previous_end, 'Sample blocks overlap'
        assert output[previous_end:start] == original[previous_end:start]
        previous_end = end
    assert output[previous_end:] == original[previous_end:]
    return (output, tile_hashes)

def decode_from_atlas(data, profile, rows):
    with Image.open(io.BytesIO(data)) as image:
        atlas = image.convert('RGBA')
    result = {}
    for c in SAMPLES:
        rect = rectangle(rows[key(c)])
        result[c] = atlas.crop(rect)
    return result

def font_metadata(path, required):
    font = TTFont(path)
    cmap = font.getBestCmap()
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes()), 'version': sorted({n.toUnicode() for n in font['name'].names if n.nameID == 5}), 'weight': font['OS/2'].usWeightClass, 'required': len(required), 'missing_required': [c for c in sorted(required) if ord(c) not in cmap], 'cmap_codepoints': len(cmap)}

def compose(profile, source, candidate, geometry):
    """Rows use actual atlas crop size and native advance, without per-letter padding."""
    title_font = ImageFont.truetype(_ptp_config.value('input_01b42a67b2'), 28)
    text_font = ImageFont.truetype(_ptp_config.value('input_01b42a67b2'), 21)
    small_font = ImageFont.truetype(_ptp_config.value('input_01b42a67b2'), 18)
    cell = profile['cell']
    logical = cell // 2
    width = 1380
    canvas = Image.new('RGB', (width, 720), (38, 42, 48))
    draw = ImageDraw.Draw(canvas)
    draw.text((28, 18), f"数乱digit · {profile['label']} · 十字对比", font=title_font, fill='#fff2d1')
    draw.text((28, 62), f'对应字：{SAMPLES}    上：原版字库    下：拟用中文字库', font=text_font, fill='white')
    draw.text((28, 98), f"候选：{profile['face_zh']} ｜逻辑字格 {logical} × {logical}，字库存储格 {cell} × {cell}", font=text_font, fill='#b9d8f7')
    effect = f"外描边半径 {profile['outline_radius']:g} 存储像素"
    if profile['embolden_radius']:
        effect = f"白色遮罩扩张半径 {profile['embolden_radius']:g} 存储像素"
    if not profile['outline_radius'] and (not profile['embolden_radius']):
        effect = '白色遮罩，无额外描边 / 加粗'
    draw.text((28, 133), f'{effect}；原始映射、字距和字格保持。', font=text_font, fill='#d4d9df')
    draw.text((28, 184), '字库存储像素 1:1（另附 2 倍最近邻放大图，供查看笔画、边缘及压缩效果）', font=text_font, fill='white')
    x0 = 240
    zoom = 1
    for y, glyphs, label in ((230, source, '原版 · 原生 DDS'), (355, candidate, '候选 · DDS 回读')):
        draw.text((28, y + 35), label, font=text_font, fill='#f1f3f5')
        for index, c in enumerate(SAMPLES):
            glyph = glyphs[c]
            canvas.paste(glyph, (x0 + index * cell, y), glyph)
        for index, c in enumerate(SAMPLES):
            draw.text((x0 + index * cell + cell // 2, y + cell + 4), c, font=small_font, anchor='mt', fill='#9eaab7')
    draw.text((28, 490), '按映射表逻辑字格缩放的 CPU 对比（实际屏幕缩放与材质颜色仍以游戏为准）', font=text_font, fill='white')
    for y, glyphs, label in ((535, source, '原版'), (593, candidate, '候选')):
        draw.text((28, y + 8), label, font=text_font, fill='white')
        for index, c in enumerate(SAMPLES):
            glyph = glyphs[c].resize((logical, logical), Image.Resampling.BILINEAR)
            canvas.paste(glyph, (x0 + index * logical, y), glyph)
    draw.text((28, 666), '仅为隔离字库样本的 CPU 预览，非实机截图；尚未制作新补丁。名札运行时颜色不在此图中模拟。', font=small_font, fill='#c1cad4')
    out = PREVIEWS / f"ten-glyph-{profile['id']}-20261206.png"
    canvas.save(out)
    strip = Image.new('RGB', (cell * 20 + 40, cell * 4 + 120), (38, 42, 48))
    sd = ImageDraw.Draw(strip)
    for y, glyphs, label in ((38, source, '原版 DDS'), (cell * 2 + 90, candidate, profile['face_zh'])):
        sd.text((20, y - 30), label, font=text_font, fill='white')
        for index, c in enumerate(SAMPLES):
            tile = glyphs[c].resize((cell * 2,) * 2, Image.Resampling.NEAREST)
            strip.paste(tile, (20 + index * cell * 2, y), tile)
    strip.save(PREVIEWS / f"ten-glyph-{profile['id']}-2x.png")
    return out

def main():
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    required = set((WORK / 'required_characters.txt').read_text('utf-8').rstrip('\n'))
    native_names = set((WORK / 'required_name_characters.txt').read_text('utf-8').rstrip('\n'))
    summary = []
    name_geometry = None
    for profile in PROFILES:
        print('Baking isolated preview', profile['id'], flush=True)
        rows = read_rows(WORK / f"original_{profile['map']}")
        raw = (WORK / f"original_{profile['atlas']}").read_bytes()
        assert raw[:4] == b'DDS ' and raw[84:88] == b'DXT5'
        assert struct.unpack_from('<II', raw, 12) == (ATLAS_SIZE, ATLAS_SIZE)
        assert len(raw) == 128 + ATLAS_SIZE * ATLAS_SIZE
        source = decode_from_atlas(raw, profile, rows)
        if profile['id'] == 'name_white':
            assert name_geometry
            geometry = name_geometry
        else:
            geometry = calibrate(profile, source)
            if profile['id'] == 'name':
                name_geometry = geometry
        rendered = raster(SHARED / profile['font'], profile['cell'], geometry['em'], geometry['x'], geometry['baseline'], profile['outline_radius'], profile['outline_rgb'], profile['embolden_radius'])
        baked, tile_hashes = patch_atlas(raw, profile, rows, rendered)
        atlas_path = WORK / f"preview_{profile['atlas']}"
        atlas_path.write_bytes(baked)
        decoded = decode_from_atlas(atlas_path.read_bytes(), profile, rows)
        samples = {}
        for c in SAMPLES:
            assert bbox(decoded[c].getchannel('A'), 64)
            samples[c] = {'native_map_record_hex': rows[key(c)].hex(), 'native_map_record_sha256': sha(rows[key(c)]), 'native_uv_rectangle': rectangle(rows[key(c)]), 'original_rgba_sha256': sha(source[c].tobytes()), 'candidate_rgba_sha256': sha(decoded[c].tobytes()), 'candidate_bc3_sha256': tile_hashes[c], 'original_ink_bbox': bbox(source[c].getchannel('A'), 64), 'candidate_ink_bbox': bbox(decoded[c].getchannel('A'), 64)}
            x0, y0, x1, y1 = rectangle(rows[key(c)])
            blocks = bytearray()
            for y in range(y0 // 4, y1 // 4):
                off = 128 + (y * (ATLAS_SIZE // 4) + x0 // 4) * 16
                blocks += baked[off:off + (x1 - x0) * 4]
            independent = decode_bc3_tile(blocks, profile['cell'], profile['cell'])
            pairs = zip(independent.tobytes(), decoded[c].tobytes())
            max_diff = max((abs(a - b) for a, b in pairs))
            assert max_diff <= 3, (profile['id'], c, max_diff)
            samples[c]['independent_bc3_max_channel_difference'] = max_diff
        needed = native_names if profile['id'].startswith('name') else required
        font_info = font_metadata(SHARED / profile['font'], needed)
        unresolved_missing = set(font_info['missing_required']) - {'�'}
        assert not unresolved_missing, font_info
        if '�' in font_info['missing_required']:
            font_info['known_corrupt_baseline_codepoints'] = ['U+FFFD']
            font_info['note'] = 'Two baseline messages contain replacement characters. Their translation defects require source-based repair before full-font coverage is finalized; no silent font fallback or text modification was made in this preview.'
        image_path = compose(profile, source, decoded, geometry)
        summary.append({**profile, 'sample': SAMPLES, 'raster': geometry, 'source_atlas_sha256': sha(raw), 'sample_atlas_path': str(atlas_path), 'sample_atlas_sha256': sha(baked), 'font_metadata': font_info, 'native_map_preserved': True, 'all_non_sample_bc3_bytes_preserved': True, 'preview': str(image_path), 'samples': samples})
        print(profile['id'], geometry, 'native DDS and independent BC3 readback PASS', flush=True)
    result = {'status': 'TEN_GLYPH_NATIVE_DDS_PREVIEWS_READY_AWAITING_USER_APPROVAL', 'sample': SAMPLES, 'profiles': summary, 'libraries': {'pillow': PIL.__version__, 'freetype': features.version_module('freetype2'), 'pillow_module': PIL.__file__}, 'runtime_tested': False, 'new_patch_produced': False, 'note': 'Candidate bytes are preview-only atlases. Font sizes and baseline values are calibrated raster settings, not recovered original face metadata or proof of GPU display.'}
    save(REPORT / 'font-preview-manifest.json', result)
    print(json.dumps({'status': result['status'], 'profiles': [{k: p[k] for k in ('id', 'face_zh', 'raster', 'preview')} for p in summary]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
