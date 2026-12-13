from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
import copy
import hashlib
import json
import math
import sqlite3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '_pydeps'))
import UnityPy
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
OUT = ROOT / 'preview/native_v2'
SOURCE = ROOT / 'extract/cache/psarc/Media/resources.assets'
SAMPLE = '東京山手恋愛，。？！'
SENTENCE = '東京山手，恋愛開始！'
SUPPLEMENT = '「小さな約束、いつまでも。」Agj'
CHARACTERS = ''.join(dict.fromkeys(SAMPLE + SENTENCE + SUPPLEMENT))
FONT_PATHS = {'chill_regular': Path(_ptp_config.value('input_094673ed77')), 'chill_bold': Path(_ptp_config.value('input_f4bb9aff3b')), 'rhr_bold': ROOT / 'candidates/resource-han-rounded/all_weights/ResourceHanRoundedCN-Bold.ttf'}
LABELS = {'original': ('原版', 'FOT-Humming Std / E'), 'chill_regular': ('候选 A', '寒蝉全圆体 Regular'), 'chill_bold': ('候选 B', '寒蝉全圆体 Bold'), 'rhr_bold': ('候选 C', '资源圆体 CN Bold')}

def digest(data):
    return hashlib.sha256(data).hexdigest()

def decode_native_glyph(rect, texture, width, height):
    """Follow the four CharacterInfo UV corners, including rotated records.

    Texture coordinates index the raw Alpha8 stream, never a previously
    flipped PNG. Pixel centres prevent boundary bleed into neighbouring cells.
    """
    uv, vert = (rect['uv'], rect['vert'])
    x, y, w, h = (uv['x'], uv['y'], uv['width'], uv['height'])
    tl = (x + w, y) if rect.get('flipped') else (x, y + h)
    tr = (x + w, y + h)
    bl = (x, y)
    gw, gh = (round(vert['width']), round(-vert['height']))
    assert gw > 0 and gh > 0
    pixels = bytearray(gw * gh)
    for gy in range(gh):
        for gx in range(gw):
            s, t = ((gx + 0.5) / gw, (gy + 0.5) / gh)
            u = tl[0] + (tr[0] - tl[0]) * s + (bl[0] - tl[0]) * t
            v = tl[1] + (tr[1] - tl[1]) * s + (bl[1] - tl[1]) * t
            px, py = (math.floor(u * width), math.floor(v * height))
            assert 0 <= px < width and 0 <= py < height
            pixels[gy * gw + gx] = texture[py * width + px]
    return Image.frombytes('L', (gw, gh), bytes(pixels))

def glyph_on_cell(rect, bitmap):
    cell = Image.new('L', (32, 32), 0)
    x, y = (round(4 + rect['vert']['x']), round(24 - rect['vert']['y']))
    assert x >= 0 and y >= 0 and (x + bitmap.width <= 32) and (y + bitmap.height <= 32)
    cell.paste(bitmap, (x, y))
    return cell

def raster_candidate(path, char):
    scale = 4
    padded = Image.new('L', (48 * scale, 48 * scale), 0)
    face = ImageFont.truetype(str(path), 22 * scale)
    ImageDraw.Draw(padded).text((12 * scale, 32 * scale), char, font=face, anchor='ls', fill=255)
    padded = padded.resize((48, 48), Image.Resampling.LANCZOS)
    bounds = padded.getbbox()
    assert bounds and bounds[0] >= 8 and (bounds[1] >= 8) and (bounds[2] <= 40) and (bounds[3] <= 40), (char, bounds)
    box = (bounds[0] - 1, bounds[1] - 1, bounds[2] + 1, bounds[3] + 1)
    bitmap = padded.crop(box)
    advance = 22.0 if ord(char) > 127 else face.getlength(char) / scale
    rect = {'index': ord(char), 'uv': {}, 'vert': {'x': float(box[0] - 12), 'y': float(32 - box[1]), 'width': float(bitmap.width), 'height': float(-bitmap.height)}, 'advance': advance, 'flipped': False}
    return (rect, bitmap)

def write_sample(key, records):
    env = UnityPy.load(str(SOURCE))
    sf = env.file
    fo, to = (sf.objects[5670], sf.objects[10])
    ft, tt = (fo.read_typetree(), to.read_typetree())
    sf.objects = {k: v for k, v in sf.objects.items() if k in {9, 10, 5670}}
    width, height = (512, 128)
    alpha = Image.new('L', (width, height), 0)
    native_records = []
    for n, (rect, bitmap) in enumerate(records):
        x, y = (n % 16 * 32, n // 16 * 32)
        assert bitmap.width <= 32 and bitmap.height <= 32 and (y + bitmap.height <= height)
        alpha.paste(bitmap, (x, y))
        rect = copy.deepcopy(rect)
        rect['uv'] = {'x': x / width, 'y': (y + bitmap.height) / height, 'width': bitmap.width / width, 'height': -bitmap.height / height}
        rect['flipped'] = False
        native_records.append(rect)
    asset_path, stream_path = (OUT / f'{key}.assets', OUT / f'{key}.assets.resS')
    ft['m_CharacterRects'] = native_records
    fo.save_typetree(ft)
    tt.update({'m_Width': width, 'm_Height': height, 'm_CompleteImageSize': width * height, 'image data': b'', 'm_StreamData': {'offset': 0, 'size': width * height, 'path': stream_path.name}})
    to.save_typetree(tt)
    asset_path.write_bytes(sf.save())
    stream_path.write_bytes(alpha.tobytes())
    check = UnityPy.load(str(asset_path))
    actual_font = check.file.objects[5670].read_typetree()
    actual_tex = check.file.objects[10].read_typetree()
    assert set(check.file.objects) == {9, 10, 5670}
    sd = actual_tex['m_StreamData']
    stream = (asset_path.parent / sd['path']).read_bytes()[sd['offset']:sd['offset'] + sd['size']]
    assert len(stream) == width * height
    readback = {}
    hashes = []
    for (expected_rect, expected_bitmap), actual_rect in zip(records, actual_font['m_CharacterRects'], strict=True):
        bitmap = decode_native_glyph(actual_rect, stream, width, height)
        assert bitmap.size == expected_bitmap.size and bitmap.tobytes() == expected_bitmap.tobytes()
        assert actual_rect['index'] == expected_rect['index']
        assert actual_rect['vert'] == expected_rect['vert']
        char = chr(actual_rect['index'])
        readback[char] = (actual_rect, bitmap)
        hashes.append({'character': char, 'record': actual_rect, 'alpha_sha256': digest(bitmap.tobytes())})
    return (readback, {'asset': str(asset_path), 'asset_sha256': digest(asset_path.read_bytes()), 'stream_sha256': digest(stream_path.read_bytes()), 'glyphs': hashes, 'independent_raw_alpha8_readback_equal': True})

def draw_run(glyphs, text, color=(255, 255, 255), effects=False):
    mask = Image.new('L', (int(len(text) * 24 + 16), 36), 0)
    x = 6.0
    for char in text:
        rect, bitmap = glyphs[char]
        mask.paste(bitmap, (round(x + rect['vert']['x']), round(25 - rect['vert']['y'])))
        x += rect['advance']
    rgb = Image.new('RGB', mask.size, (51, 54, 62))
    if effects:
        for offset, shade in [((-1, -1), (102, 102, 102)), ((1, 1), (96, 96, 96))]:
            shifted = Image.new('L', mask.size, 0)
            shifted.paste(mask, offset)
            rgb.paste(Image.new('RGB', rgb.size, shade), mask=shifted)
    rgb.paste(Image.new('RGB', rgb.size, color), mask=mask)
    return rgb

def main():
    assert len(SAMPLE) == 10
    OUT.mkdir(parents=True, exist_ok=True)
    env = UnityPy.load(str(SOURCE))
    ft = env.file.objects[5670].read_typetree()
    tex = env.file.objects[10].read_typetree()
    stream = SOURCE.with_name(tex['m_StreamData']['path']).read_bytes()
    stream = stream[tex['m_StreamData']['offset']:tex['m_StreamData']['offset'] + tex['m_StreamData']['size']]
    original = {r['index']: r for r in ft['m_CharacterRects']}
    assert all((ord(c) in original for c in CHARACTERS))
    records = [(copy.deepcopy(original[ord(c)]), decode_native_glyph(original[ord(c)], stream, tex['m_Width'], tex['m_Height'])) for c in CHARACTERS]
    all_glyphs, manifests = ({}, {})
    all_glyphs['original'], manifests['original'] = write_sample('original', records)
    with sqlite3.connect(str(ROOT / 'db/TOKYOヤマノテBOYS for V FAN DISC.sqlite')) as db:
        translations = [json.loads(x[0])['rengong'] for x in db.execute('select machineTrans from artificialtrans')]
    required = set(''.join(translations))
    for key, path in FONT_PATHS.items():
        cmap = TTFont(path).getBestCmap()
        assert all((ord(c) in cmap for c in CHARACTERS))
        all_glyphs[key], manifests[key] = write_sample(key, [raster_candidate(path, c) for c in CHARACTERS])
        manifests[key].update({'source_font': str(path), 'source_font_sha256': digest(path.read_bytes()), 'raster_px': 22, 'oversampling': 4, 'baseline': 'shared; Pillow ls', 'synthetic_emboldening': 0, 'baked_outline': 0, 'required_database_characters': len(required), 'database_missing_characters': sorted(required - set(map(chr, cmap))), 'native_mapping_missing_count': len(set(original) - set(cmap))})
    label_face = ImageFont.truetype(str(FONT_PATHS['chill_regular']), 19)
    small = ImageFont.truetype(str(FONT_PATHS['chill_regular']), 16)
    heading = ImageFont.truetype(str(FONT_PATHS['chill_bold']), 25)
    rows = list(LABELS)
    width, row_height = (1180, 190)
    canvas = Image.new('RGB', (width, 150 + row_height * len(rows) + 65), (23, 26, 32))
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 14), 'TOKYO ヤマノテ BOYS FAN DISC · 字库十字对照', font=heading, fill='white')
    draw.text((24, 52), f'同一组十字：{SAMPLE}   原字库 22px；中文候选按 22px 重新栅格化。', font=label_face, fill=(200, 205, 215))
    draw.text((24, 82), '每行大字为字库回读后放大 3 倍；下方为原尺寸连续字样。旋转、基线、标点均按原生记录处理。', font=small, fill=(185, 193, 206))
    draw.text((24, 108), '静态字库预览，非游戏截图；保留原生阴影和描边图层，最终游戏画面尚未运行验证。', font=small, fill=(238, 193, 119))
    for n, key in enumerate(rows):
        y = 150 + row_height * n
        name, family = LABELS[key]
        draw.text((24, y + 6), name, font=heading, fill=(110, 209, 178) if key == 'original' else (134, 184, 253))
        draw.text((24, y + 41), family, font=label_face, fill=(230, 232, 239))
        draw.text((24, y + 72), '同字格 · 3×', font=small, fill=(180, 186, 198))
        for col, char in enumerate(SAMPLE):
            rect, bitmap = all_glyphs[key][char]
            mask = glyph_on_cell(rect, bitmap)
            tile = Image.composite(Image.new('RGB', mask.size, 'white'), Image.new('RGB', mask.size, (51, 54, 62)), mask)
            tile = tile.resize((96, 96), Image.Resampling.NEAREST)
            canvas.paste(tile, (216 + col * 94, y))
        draw.text((24, y + 114), '原尺寸 / 图层效果', font=small, fill=(180, 186, 198))
        run = draw_run(all_glyphs[key], SAMPLE, effects=True)
        canvas.paste(run, (216, y + 112))
        sentence = draw_run(all_glyphs[key], SENTENCE, effects=True)
        canvas.paste(sentence, (525, y + 112))
        supplement = draw_run(all_glyphs[key], SUPPLEMENT, effects=False)
        canvas.paste(supplement, (216, y + 151))
    draw.text((24, canvas.height - 46), f'覆盖：图中 {len(LABELS) - 1} 种候选均覆盖译库 3,449 个有效字符；另 1 个为损坏符 U+FFFD，需修复。', font=small, fill=(209, 214, 222))
    draw.text((24, canvas.height - 23), '最终补译和姓名输入范围仍需全量复核；当前仅制作预览小样，尚未生成汉化补丁。', font=small, fill=(209, 214, 222))
    png = OUT / f'FAN_DISC_font_comparison_{OUT.name}.png'
    canvas.save(png)
    report = {'title_id': 'PCSG01049', 'preview_only': True, 'approval_status': 'pending', 'runtime_tested': False, 'sample': SAMPLE, 'source_asset_sha256': digest(SOURCE.read_bytes()), 'source_stream_sha256': digest(stream), 'native_source_rotated_sample_characters': [c for c in CHARACTERS if original[ord(c)].get('flipped')], 'families': manifests, 'preview': str(png), 'preview_sha256': digest(png.read_bytes())}
    (OUT / 'preview_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(png)
    print('SHA256', report['preview_sha256'])
    print('native samples', {k: len(v) for k, v in all_glyphs.items()})
    print('native original mapping misses', {k: v.get('native_mapping_missing_count') for k, v in manifests.items()})
if __name__ == '__main__':
    main()
