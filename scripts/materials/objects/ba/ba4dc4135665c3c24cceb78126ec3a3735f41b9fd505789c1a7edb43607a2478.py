"""Ten-glyph preview in native UF records; never builds a release or full font.

Original and candidate samples keep the source palette, stored cell sizes,
unknown header bytes and footer. Runtime shader modulation/display scale and
advance remain separate, unproven properties; these are native-pixel previews.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from font_format import read_font, decode, utf8key
WORK = Path(__file__).resolve().parent
FONT_ROOT = Path(_ptp_config.value('input_2c9da76040'))
HELPERS = Path(_ptp_config.value('input_9f4128ec3d'))
sys.path.insert(0, str(HELPERS))
from indexed_uf_raster import bake_glyph_round
SAMPLE = '少女王子物語夢愛希望'
assert len(SAMPLE) == 10
DETAIL = '少女，爱与希望。'
LABEL = ImageFont.truetype(_ptp_config.value('input_534e72c79d'), 22)
SMALL = ImageFont.truetype(_ptp_config.value('input_534e72c79d'), 17)
CONFIGS = [{'native': 'advfont.ffu', 'label': 'advfont.ffu — 思源黑体 SC Medium（轻微增粗）', 'font': 'source-han-sans/SourceHanSansSC-Medium.otf', 'raster_size': 68, 'baseline': 64, 'outline': 3.5, 'embolden': 0.25, 'edge_softness': 0.0}, {'native': 'font_Normal.ffu', 'label': 'font_Normal.ffu — 思源宋体 SC Bold（轻微软边）', 'font': 'source-han-serif/SourceHanSerifSC-Bold.otf', 'raster_size': 58, 'baseline': 59, 'outline': 2.0, 'embolden': 0.25, 'edge_softness': 0.35}, {'native': 'sysfont.ffu', 'label': 'sysfont.ffu — 思源黑体 SC Bold', 'font': 'source-han-sans/SourceHanSansSC-Bold.otf', 'raster_size': 28, 'baseline': 28, 'outline': 0.0, 'embolden': 0.0, 'edge_softness': 0.0}]

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def subset(source, chars, replacements=None):
    """Write a bounded native-format sample, preserving original native extras."""
    font = read_font(source)
    chars = list(dict.fromkeys(chars))
    replacements = replacements or {}
    ranges, records, bitmap = ([], bytearray(), bytearray())
    for i, char in enumerate(sorted(chars, key=utf8key)):
        key = utf8key(char)
        if key in font['mapping']:
            glyph = font['glyphs'][font['mapping'][key]]
        else:
            assert char in replacements
            w, h, raw = replacements[char]
            glyph = {'width': w, 'height': h, 'bytes': raw, 'extra_bytes': 0, 'pixel_bytes': len(raw)}
        if char in replacements:
            w, h, pixels = replacements[char]
            assert w == glyph['width'] and h == glyph['height']
            payload = pixels + glyph['bytes'][glyph['pixel_bytes']:]
        else:
            w, h, payload = (glyph['width'], glyph['height'], glyph['bytes'])
        if ranges and key == ranges[-1][1]:
            ranges[-1][1] += 1
        else:
            ranges.append([key, key + 1, i])
        records.extend(struct.pack(font['endian'] + 'BBHI', w, h, len(payload), len(bitmap)))
        bitmap.extend(payload)
    rs = 32 + len(font['prefix'])
    table = rs + 12 * len(ranges)
    pixels = table + len(records)
    end = pixels + len(bitmap)
    header = bytearray(source[:32])
    struct.pack_into(font['endian'] + 'H', header, 2, len(ranges))
    struct.pack_into(font['endian'] + 'I', header, 4, len(chars))
    struct.pack_into(font['endian'] + '4I', header, 16, end, rs, table, pixels)
    return bytes(header) + font['prefix'] + b''.join((struct.pack(font['endian'] + '3I', *r) for r in ranges)) + records + bitmap + font['footer']

def independent_decode(path, char):
    """Separate direct-table decoder; does not call font_format/read_font."""
    raw = path.read_bytes()
    assert raw[:2] == b'UF'
    count = int.from_bytes(raw[4:8], 'little')
    nr = int.from_bytes(raw[2:4], 'little')
    end, rs, gs, ps = struct.unpack_from('<4I', raw, 16)
    assert rs + nr * 12 == gs and gs + count * 8 == ps and (ps <= end <= len(raw))
    found = []
    for n in range(nr):
        first, stop, index = struct.unpack_from('<3I', raw, rs + n * 12)
        if first <= utf8key(char) < stop:
            found.append(index + utf8key(char) - first)
    assert len(found) == 1 and found[0] < count
    w, h, length, offset = struct.unpack_from('<BBHI', raw, gs + found[0] * 8)
    stride = (w + 7) // 8 * 8
    assert length in (stride * h // 2, stride * h // 2 + 2)
    assert ps + offset + length <= end
    pal = [tuple(raw[40 + i * 4:44 + i * 4]) for i in range(16)]
    pix = raw[ps + offset:ps + offset + stride * h // 2]
    image = Image.new('RGBA', (w, h))
    for y in range(h):
        for x in range(w):
            value = pix[y * stride // 2 + x // 2]
            index = value >> 4 if x % 2 == 0 else value & 15
            image.putpixel((x, y), pal[index])
    return (image, {'cell': [w, h], 'payload_sha256': sha(raw[ps + offset:ps + offset + length]), 'rgba_sha256': sha(image.tobytes())})

def compose(images, *, grid=False, scale=1):
    row = Image.new('RGBA', (sum((i.width for i in images)), max((i.height for i in images))), '#737986')
    pen = 0
    for img in images:
        row.alpha_composite(img, (pen, 0))
        pen += img.width
    if grid:
        pen = 0
        d = ImageDraw.Draw(row)
        for img in images:
            d.line((pen, 0, pen, row.height - 1), fill='#a6aab2', width=1)
            pen += img.width
        d.line((row.width - 1, 0, row.width - 1, row.height - 1), fill='#a6aab2', width=1)
    return row.convert('RGB').resize((row.width * scale, row.height * scale), Image.Resampling.NEAREST)

def main():
    out = WORK / 'font_previews' / 'proposal_v2'
    assert not (out / 'preview_manifest.json').exists(), 'Preserve previous preview revisions; use a new folder.'
    out.mkdir(parents=True, exist_ok=True)
    evidence, panels = ([], [])
    for cfg in CONFIGS:
        raw = (WORK / 'original_fonts' / cfg['native']).read_bytes()
        native = read_font(raw)
        source_font = FONT_ROOT / cfg['font']
        with TTFont(source_font) as face:
            cmap = face.getBestCmap()
            missing = [c for c in SAMPLE + DETAIL if ord(c) not in cmap]
            assert not missing, (cfg['native'], missing)
        chars = list(dict.fromkeys(SAMPLE + DETAIL))
        original_chars = [c for c in chars if utf8key(c) in native['mapping']]
        replacements = {}
        default = native['glyphs'][native['mapping'][utf8key('少')]]
        for char in chars:
            g = native['glyphs'][native['mapping'][utf8key(char)]] if utf8key(char) in native['mapping'] else default
            draw_width = max(default['width'], g['width'])
            try:
                data = bake_glyph_round(char, source_font, draw_width, g['height'], native['palette'], raster_size=cfg['raster_size'], baseline=cfg['baseline'], outline=cfg['outline'], embolden=cfg['embolden'], edge_softness=cfg['edge_softness'], supersample=4)
            except ValueError as error:
                raise ValueError((cfg['native'], char, str(error))) from error
            if draw_width != g['width']:
                stride = (draw_width + 7) // 8 * 8
                packed = np.frombuffer(data, dtype=np.uint8).reshape(g['height'], stride // 2)
                indices = np.empty((g['height'], stride), dtype=np.uint8)
                indices[:, ::2], indices[:, 1::2] = (packed >> 4, packed & 15)
                alpha = np.asarray(native['palette'], dtype=np.uint8)[indices[:, g['width']:draw_width], 3]
                assert not alpha.any(), ('native punctuation crop would remove ink', cfg['native'], char)
                new_stride = (g['width'] + 7) // 8 * 8
                clipped = np.full((g['height'], new_stride), native['transparent_index'], dtype=np.uint8)
                clipped[:, :g['width']] = indices[:, :g['width']]
                data = (clipped[:, ::2] << 4 | clipped[:, 1::2]).tobytes()
            replacements[char] = (g['width'], g['height'], data)
        original_path = out / (cfg['native'] + '.original_sample.ffu')
        candidate_path = out / (cfg['native'] + '.candidate_sample.ffu')
        original_path.write_bytes(subset(raw, original_chars))
        candidate_path.write_bytes(subset(raw, chars, replacements))
        checked = []
        row_images = []
        for path, expected_original in [(original_path, True), (candidate_path, False)]:
            parsed = read_font(path.read_bytes())
            assert parsed['prefix'] == native['prefix'] and parsed['footer'] == native['footer']
            images = []
            for char in SAMPLE:
                image, record = independent_decode(path, char)
                other, g = decode(parsed, char)
                assert image.tobytes() == other.tobytes()
                if expected_original:
                    baseline_img, original_g = decode(native, char)
                    assert baseline_img.tobytes() == image.tobytes() and g['bytes'] == original_g['bytes']
                else:
                    assert g['bytes'][:g['pixel_bytes']] == replacements[char][2]
                images.append(image)
                checked.append({'set': 'original' if expected_original else 'candidate', 'char': char, **record})
            row_images.append(images)
        cell_w, cell_h = row_images[0][0].size
        title = cfg['label']
        panel = Image.new('RGB', (max(1060, 10 * cell_w + 170), 155 + cell_h * 2), '#eef0f3')
        d = ImageDraw.Draw(panel)
        d.text((20, 8), title, font=LABEL, fill='#142035')
        d.text((20, 42), f'相同原字格 {cell_w}×{cell_h}；本图为字库原生像素，非游戏截图或最终屏幕字号', font=SMALL, fill='#39465b')
        for k, label in enumerate(('原版', '拟用中文')):
            y = 80 + k * (cell_h + 28)
            d.text((20, y + cell_h // 2 - 13), label, font=LABEL, fill='#142035')
            panel.paste(compose(row_images[k]), (140, y))
        dest = out / (cfg['native'] + '_十字对比.png')
        panel.save(dest)
        enlarged = Image.new('RGB', (max(1200, cell_w * 20 + 170), cell_h * 4 + 178), '#eef0f3')
        d = ImageDraw.Draw(enlarged)
        d.text((20, 8), title + ' / 2倍像素放大', font=LABEL, fill='#142035')
        d.text((20, 43), '同十字：少女王子物語夢愛希望；仅用于对比字形，字距和屏幕缩放另行核定', font=SMALL, fill='#39465b')
        for k, label in enumerate(('原版', '拟用中文')):
            y = 85 + k * (cell_h * 2 + 30)
            d.text((20, y + cell_h - 13), label, font=LABEL, fill='#142035')
            enlarged.paste(compose(row_images[k], grid=True, scale=2), (140, y))
        enlarged_path = out / (cfg['native'] + '_十字对比_2倍.png')
        enlarged.save(enlarged_path)
        detail_images = [independent_decode(candidate_path, c)[0] for c in DETAIL]
        compose(detail_images).save(out / (cfg['native'] + '_基线标点.png'))
        panels.append(panel)
        evidence.append({**cfg, 'source_font': str(source_font), 'source_font_sha256': sha(source_font.read_bytes()), 'original_font_sha256': sha(raw), 'original_sample': str(original_path), 'candidate_sample': str(candidate_path), 'candidate_sample_sha256': sha(candidate_path.read_bytes()), 'native_image': str(dest), 'enlarged_image': str(enlarged_path), 'records': checked, 'new_glyphs_in_preview_only': [c for c in chars if c not in original_chars]})
    total = Image.new('RGB', (max((p.width for p in panels)), sum((p.height for p in panels)) + 105), '#eef0f3')
    d = ImageDraw.Draw(total)
    d.text((20, 12), '《忍び、恋うつつ》原字库 → 中文候选 / 十字对比', font=LABEL, fill='#142035')
    d.text((20, 48), '按原版调色板解码；保留每套原字格；非实机画面，颜色调制、显示字号及实际字距待核定', font=SMALL, fill='#39465b')
    y = 100
    for panel in panels:
        total.paste(panel, (0, y))
        y += panel.height
    overview = out / '三套字体_十字对比.png'
    total.save(overview)
    report = {'sample': SAMPLE, 'characters': len(SAMPLE), 'approval': 'pending', 'runtime_tested': False, 'preview_type': 'native UF palette pixels, CPU decoded, stored-cell origins; not verified screen scale/spacing/shader', 'overview': str(overview), 'fonts': evidence}
    (out / 'preview_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'overview': str(overview), 'fonts': [{k: row[k] for k in ('native', 'label', 'raster_size', 'baseline', 'outline', 'enlarged_image')} for row in evidence], 'approval': 'pending', 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
