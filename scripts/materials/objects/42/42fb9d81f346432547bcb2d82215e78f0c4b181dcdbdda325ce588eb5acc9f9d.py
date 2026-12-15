"""Create native-palette sample records and compare original GHP faces."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from collections import Counter
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
ROOT = Path(_ptp_config.value('input_ee5184e806'))
sys.path.insert(0, str(ROOT / 'tools'))
from bws_ffu_font import read_uf, utf8key
spec = importlib.util.spec_from_file_location('ghp_raster', _ptp_config.value('input_2b786bf409'))
raster = importlib.util.module_from_spec(spec)
spec.loader.exec_module(raster)
SAMPLE = '少女心物語夢愛希望恋'
TITLE_FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
FONTS = ROOT / 'resources/fonts/GHP-font-candidates-20261204'

class GlyphWidthError(ValueError):
    pass

def decode(width, height, packed, prefix):
    """Read nibble indices independently of the sample baker."""
    stride = (width + 7) // 8 * 8
    assert len(packed) == stride // 2 * height
    b = np.frombuffer(packed, dtype=np.uint8).reshape(height, stride // 2)
    indices = np.empty((height, stride), dtype=np.uint8)
    indices[:, 0::2] = np.right_shift(b, 4)
    indices[:, 1::2] = np.bitwise_and(b, 15)
    pal = np.frombuffer(prefix[8:72], dtype=np.uint8).reshape(16, 4)[:, [2, 1, 0, 3]]
    return Image.fromarray(pal[indices[:, :width]], 'RGBA')

def bounds(image):
    alpha = image.getchannel('A')
    return alpha.point(lambda x: 255 if x >= 32 else 0).getbbox()

def candidate(font, path, chars, size, baseline, outline, embolden=0):
    pal = [tuple((font.prefix[8 + 4 * i + j] for j in (2, 1, 0, 3))) for i in range(16)]
    face = ImageFont.truetype(str(path), size * 4)
    cells = []
    for ch in chars:
        w, h, _ = font.glyphs[font.mapping[utf8key(ch)]]
        natural_width = max(w, math.ceil(face.getlength(ch) / 4))
        payload = raster.bake_glyph_round(ch, path, natural_width, h, pal, raster_size=size, baseline=baseline, outline=outline, embolden=embolden, supersample=4)
        if natural_width != w:
            view = decode(natural_width, h, payload, font.prefix)
            outside = view.getchannel('A').crop((w, 0, natural_width, h))
            if outside.getextrema()[1] >= 32:
                raise GlyphWidthError((ch, 'natural glyph exceeds original record width', w, natural_width))
            indices = np.empty((h, (natural_width + 7) // 8 * 8), dtype=np.uint8)
            packed = np.frombuffer(payload, dtype=np.uint8).reshape(h, -1)
            indices[:, 0::2] = packed >> 4
            indices[:, 1::2] = packed & 15
            transparent = next((i for i, c in enumerate(pal) if c[3] == 0))
            cropped = np.full((h, (w + 7) // 8 * 8), transparent, dtype=np.uint8)
            cropped[:, :w] = indices[:, :w]
            payload = (cropped[:, 0::2] << 4 | cropped[:, 1::2]).tobytes()
        cell = decode(w, h, payload, font.prefix)
        assert cell.getbbox(), ch
        cells.append((ch, w, h, payload, cell))
    return cells

def calibration(font, path, outline):
    target = np.asarray([bounds(decode(*font.glyphs[font.mapping[utf8key(c)]], font.prefix)) for c in SAMPLE])
    high = font.glyphs[font.mapping[utf8key(SAMPLE[0])]][1] > 50
    candidates = []
    for size in range(63, 77) if high else range(26, 32):
        face = ImageFont.truetype(str(path), size)
        raw = np.asarray([face.getbbox(c, anchor='ls') for c in SAMPLE], dtype=float)
        baseline = round(float(np.mean((target[:, 1] + target[:, 3] - raw[:, 1] - raw[:, 3]) / 2)))
        try:
            cells = candidate(font, path, SAMPLE, size, baseline, outline)
        except (raster.GlyphClippingError, GlyphWidthError):
            continue
        actual = np.asarray([bounds(c[-1]) for c in cells])
        score = float(np.abs(actual - target).mean())
        candidates.append((score, size, baseline, cells))
    assert candidates, path
    return min(candidates, key=lambda x: x[0])

def draw_sheet(name, source, variants, output, *, zoom=2):
    width = 1260
    col = 205
    cellh = source.glyphs[source.mapping[utf8key(SAMPLE[0])]][1]
    block = cellh * zoom + 60
    height = 120 + 2 * (len(variants) + 1) * block + 60
    image = Image.new('RGB', (width, height), '#24313c')
    draw = ImageDraw.Draw(image)
    title = ImageFont.truetype(str(TITLE_FONT), 30)
    label = ImageFont.truetype(str(TITLE_FONT), 24)
    small = ImageFont.truetype(str(TITLE_FONT), 20)
    draw.text((24, 16), name, font=title, fill='white')
    draw.text((24, 60), f'原版实际字库 ↔ 中文候选；相同字格，{zoom}倍像素放大；非游戏截图', font=small, fill='#c6d6e3')
    y = 110
    for group in (SAMPLE[:5], SAMPLE[5:]):
        rows = [('原版字库', [(c, *source.glyphs[source.mapping[utf8key(c)]], None) for c in group], None)]
        for v in variants:
            subset = [r for r in v['cells'] if r[0] in group]
            rows.append((v['label'], subset, v))
        for lab, cells, v in rows:
            draw.text((24, y), lab, font=label, fill='#f4ca8c' if v else '#f2f6fa')
            y += 36
            for i, cell in enumerate(cells):
                c, w, h, payload, img = cell
                if img is None:
                    img = decode(w, h, payload, source.prefix)
                x = 28 + i * col
                bg = Image.new('RGBA', img.size, '#31404c')
                bg.alpha_composite(img)
                big = bg.convert('RGB').resize((w * zoom, h * zoom), Image.Resampling.NEAREST)
                image.paste(big, (x, y))
                draw.rectangle((x, y, x + w * zoom, y + h * zoom), outline='#7d8e9a', width=1)
                draw.text((x + w * zoom + 8, y + max(0, h * zoom // 2 - 10)), c, font=small, fill='#ced9e4')
            y += cellh * zoom + 24
        y += 18
    image.crop((0, 0, width, y + 20)).save(output)

def main():
    record_dir = WORK / 'font_preview_records'
    record_dir.mkdir(exist_ok=True)
    faces = {name: read_uf((WORK / 'source_fonts' / (name + '.ffu')).read_bytes()) for name in ('advfont', 'sysfont')}
    required = set(SAMPLE)
    reviewed = json.loads((WORK / 'reviewed_translation_overrides.json').read_text('utf-8'))
    overrides = {(r['archive'], r['file'], r['first_record_field']): r for r in reviewed}
    with (WORK / 'aligned_rows.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            key = (row['archive'], row['file'], row['records'][0][0])
            target = row['translation']
            if key in overrides:
                override = overrides[key]
                assert override['source'] == row['source'] and override['database_translation'] == target
                target = override['translation']
            required.update((c for c in target if ord(c) >= 32 and (not c.isspace()) and (c != '\u200b')))
    report = {'samples': SAMPLE, 'rendering': 'native original bitmaps and re-opened candidate native-palette records', 'runtime_tested': False, 'required_story_characters': len(required), 'faces': []}
    plans = [('advfont', '对白 / 名札 / 选择等所用主字体', [('思源黑体 Bold（候选 A）', FONTS / 'source-han-sans/SourceHanSansSC-Bold.otf', 3.5), ('思源黑体 Heavy（候选 B）', FONTS / 'source-han-sans/SourceHanSansSC-Heavy.otf', 3.5)]), ('sysfont', '系统 / 菜单等所用小字体', [('思源黑体 Medium（候选 A）', FONTS / 'source-han-sans/SourceHanSansSC-Medium.otf', 0), ('思源黑体 Bold（候选 B）', FONTS / 'source-han-sans/SourceHanSansSC-Bold.otf', 0)])]
    for key, title, choices in plans:
        font = faces[key]
        variants = []
        for label, path, outline in choices:
            with TTFont(path) as ft:
                cmap = ft.getBestCmap()
                missing = sorted((c for c in required if ord(c) not in cmap))
            assert not missing, (path, missing)
            score, size, baseline, cells = calibration(font, path, outline)
            tag = path.stem
            recs = []
            decoded = []
            for c, w, h, payload, img in cells:
                record = struct.pack('>BBHI', w, h, len(payload), 0) + payload
                dest = record_dir / f'{key}_{tag}_U{ord(c):04X}.bin'
                if dest.exists():
                    assert dest.read_bytes() == record
                else:
                    dest.write_bytes(record)
                raw = dest.read_bytes()
                rw, rh, length, offset = struct.unpack_from('>BBHI', raw)
                assert (rw, rh, length, offset) == (w, h, len(payload), 0)
                img2 = decode(rw, rh, raw[8:], font.prefix)
                assert img2.tobytes() == img.tobytes()
                decoded.append((c, w, h, raw[8:], img2))
                recs.append({'character': c, 'path': str(dest), 'sha256': hashlib.sha256(raw).hexdigest(), 'width': w, 'height': h, 'ink_bounds': bounds(img2)})
            variants.append({'label': label, 'cells': decoded})
            report['faces'].append({'native_font': key, 'label': label, 'font_path': str(path), 'font_sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'raster_size': size, 'baseline': baseline, 'outline_native_pixels': outline, 'embolden_native_pixels': 0, 'supersample': 4, 'size_calibration_bbox_error': score, 'missing_story_characters': missing, 'sample_records': recs})
            print(key, label, 'size', size, 'baseline', baseline, 'outline', outline, 'error', score, flush=True)
        out = WORK / (key + '_font_comparison_v2.png')
        draw_sheet(title, font, variants, out, zoom=2 if key == 'advfont' else 4)
    (WORK / 'font_comparison_v2.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    sentence = '少女、夢。希望、恋……。'
    canvas = Image.new('RGB', (1260, 760), '#24313c')
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(str(TITLE_FONT), 25)
    draw.text((24, 16), '连续文字与标点：原版字库及建议方案（静态像素预览）', font=label, fill='white')
    y = 65
    for key, weight, zoom in (('advfont', 'Heavy', 1), ('sysfont', 'Bold', 2)):
        source = faces[key]
        setting = next((f for f in report['faces'] if f['native_font'] == key and f'{weight}（' in f['label']))
        prepared = candidate(source, Path(setting['font_path']), sentence, setting['raster_size'], setting['baseline'], setting['outline_native_pixels'])
        original = [(c, *source.glyphs[source.mapping[utf8key(c)]], None) for c in sentence]
        for name, cells in ((f'{key} 原版；字格按{zoom}倍拼接', original), (setting['label'], prepared)):
            draw.text((24, y), name, font=label, fill='#d7e4ed')
            y += 36
            x = 24
            for ch, w, h, payload, im in cells:
                if im is None:
                    im = decode(w, h, payload, source.prefix)
                if zoom != 1:
                    im = im.resize((w * zoom, h * zoom), Image.Resampling.NEAREST)
                canvas.paste(im, (x, y), im)
                x += w * zoom
            assert x < 1260
            y += source.glyphs[source.mapping[utf8key(SAMPLE[0])]][1] * zoom + 18
    canvas.crop((0, 0, 1260, y + 20)).save(WORK / 'continuous_font_preview_v2.png')
if __name__ == '__main__':
    main()
