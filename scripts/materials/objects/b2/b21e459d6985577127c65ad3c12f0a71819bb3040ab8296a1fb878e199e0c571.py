"""Independent compiled BC4 readback, coverage and neighboring-cell pin audit."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
from collections import Counter
import hashlib
import json
import unicodedata
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from intake import ROOT, REPORT, save, progress
from native_font_sample import NativeFont
from bake_approved_font import encode_blocks

def decode_sheets(font):
    addresses = np.array([font.address(0, x, y) - font.data_start for y in range(256) for x in range(256)]) // 8
    result = []
    for sheet in range(font.texture.array_count):
        start = font.data_start + sheet * font.texture.image_size
        blocks = np.frombuffer(font.data[start:start + font.texture.image_size], dtype=np.uint8).reshape(-1, 8)
        image = Image.frombytes('L', (1024, 1024), blocks[addresses].tobytes(), 'bcn', 4)
        result.append(image.transpose(Image.Transpose.FLIP_TOP_BOTTOM))
    return result

def main():
    target = ROOT / 'font_full_v3r2/main.bffnt'
    font = NativeFont(target.read_bytes())
    sheets = decode_sheets(font)
    metrics = json.loads((ROOT / 'font_full_v3r2/metrics.json').read_text('utf-8'))
    approved = json.loads((REPORT / '字体浅色描边预览_v3.json').read_text('utf-8'))
    sample_font = NativeFont(Path(approved['native_sample_file']).read_bytes())
    decoded, native = ({}, {})
    for cp in font.font.char_map:
        char = chr(cp)
        index, sheet, x, y = font.box(char)
        image = sheets[sheet].crop((x, y, x + 55, y + 62))
        decoded[char] = image
        width = font.font.get_char_width(index)
        native[char] = {'glyph_index': index, 'left': width.left, 'glyph_width': width.glyph_width, 'advance': width.char_width, 'bbox': image.getbbox(), 'native_mask_sha256': hashlib.sha256(image.tobytes()).hexdigest(), 'raster_size': metrics[char]['raster_size']}
    for sample in approved['samples']:
        assert native[sample['char']]['native_mask_sha256'] == sample['native_decoded_sha256']
    faces = {size: ImageFont.truetype(_ptp_config.value('input_e32297a49d'), size * 4) for size in (46, 48)}

    def expected_mask(char):
        if char in approved['sample_text']:
            return sample_font.glyph(char)
        m = metrics[char]
        padding = 16
        size = (87 * 4, 94 * 4)
        face = faces[m['raster_size']]
        ox = 1 if unicodedata.east_asian_width(char) in ('F', 'W') else 0
        pos = ((padding + ox) * 4, (padding + 48) * 4)
        fill, stroke = (Image.new('L', size), Image.new('L', size))
        ImageDraw.Draw(fill).text(pos, char, font=face, anchor='ls', fill=255)
        ImageDraw.Draw(stroke).text(pos, char, font=face, anchor='ls', fill=255, stroke_width=5, stroke_fill=255)
        a = np.asarray(fill.resize((87, 94), Image.Resampling.LANCZOS), dtype=np.uint32)
        edge = np.asarray(stroke.resize((87, 94), Image.Resampling.LANCZOS), dtype=np.uint32)
        whole = Image.fromarray((a + ((255 - a) * edge * 127 + 32512) // 65025).astype(np.uint8))
        mask = whole.crop((padding + m['left'], padding, padding + m['left'] + 55, padding + 62))
        assert hashlib.sha256(mask.tobytes()).hexdigest() == m['mask_sha256'], char
        return mask
    inverse = {index: chr(cp) for cp, index in font.font.char_map.items()}
    affected = set()
    for char in approved['sample_text']:
        index = font.font.char_map[ord(char)]
        sheet, row, column = font.font.get_glyph_position(index)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                rr, cc = (row + dy, column + dx)
                if 0 <= rr < 16 and 0 <= cc < 18:
                    neighbor = sheet * 288 + rr * 18 + cc
                    if neighbor in inverse:
                        affected.add(inverse[neighbor])
    expected_atlas = {font.box(c)[1]: Image.new('L', (1024, 1024)) for c in affected}
    context = set(affected)
    for char in list(affected):
        index = font.font.char_map[ord(char)]
        sheet, row, column = font.font.get_glyph_position(index)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                rr, cc = (row + dy, column + dx)
                if 0 <= rr < 16 and 0 <= cc < 18:
                    ni = sheet * 288 + rr * 18 + cc
                    if ni in inverse:
                        context.add(inverse[ni])
    for char in context:
        _, sheet, x, y = font.box(char)
        expected_atlas[sheet].paste(expected_mask(char), (x, y))
    expected_decoded = {}
    for sheet, atlas in expected_atlas.items():
        blocks = encode_blocks(atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM))
        expected_decoded[sheet] = Image.frombytes('L', (1024, 1024), blocks.tobytes(), 'bcn', 4).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    differences = []
    for char in affected - set(approved['sample_text']):
        _, sheet, x, y = font.box(char)
        width = native[char]['glyph_width']
        a = np.asarray(decoded[char].crop((0, 0, width, 62))).astype(int)
        b = np.asarray(expected_decoded[sheet].crop((x, y, x + width, y + 62))).astype(int)
        if np.any(a != b):
            differences.append({'char': char, 'changed_pixels': int(np.count_nonzero(a != b)), 'maximum_error': int(np.max(np.abs(a - b))), 'expected_nonzero_affected': int(np.count_nonzero((a != b) & (b > 0)))})
    save(REPORT / '样本相邻字格核验.json', {'audited_neighbor_glyphs': len(affected) - 10, 'differences': differences})
    assert not differences, differences
    save(ROOT / 'font_full_v3r2/metrics_native.json', native)
    record = json.loads((REPORT / '完整字库构建记录.json').read_text('utf-8'))
    record.update({'native_mapping_count': len(native), 'all_sheets_independently_decoded': 38, 'approved_samples_exact': True, 'adjacent_glyphs_exact': len(affected) - 10, 'raster_policy': 'CJK and punctuation 48px; proportional Latin/Cyrillic and fullwidth Latin optically calibrated at46px to retain original native cell, advance and common baseline. Approved ten glyphs remain byte-identical.', 'glyphs_by_raster_size': dict(Counter((m['raster_size'] for m in native.values())))})
    save(REPORT / '完整字库构建记录.json', record)
    strips = ['星空月夜心恋世界約束', '0123456789 ABCDEFG Wjy', '你好，世界。！？「约定」……——', '※姓和名各限五个字。']
    canvas = Image.new('RGB', (1500, 520), '#263746')
    draw = ImageDraw.Draw(canvas)
    label = ImageFont.truetype(_ptp_config.value('input_9c2f2aaed9'), 23)
    draw.text((25, 15), '完整字库原生回读 QA｜同一基线、实际步长；CPU 预览，非游戏截图', font=label, fill='white')
    for i, text in enumerate(strips):
        pen = 30
        for char in text:
            m = native[char]
            mask = decoded[char].crop((0, 0, m['glyph_width'], 62))
            glyph = Image.new('RGB', mask.size, 'white')
            canvas.paste(glyph, (pen + m['left'], 80 + i * 104), mask)
            pen += m['advance']
    canvas.save(REPORT / '完整字库_标点拉丁数字回读.png')
    progress(f'完整字库38张BC4纹理已用独立编译解码器全部回读；{len(native)}映射有效，获批十字逐像素相同，相邻字格未受样本保留影响。拉丁/西里尔字形按原版比例在同基线校准，中文48px不变，准备最终文字覆盖检查。')
    print(json.dumps({'status': 'PASS', 'native_glyphs': len(native), 'neighbor_glyphs': len(affected) - 10, 'differences': differences}, ensure_ascii=False))
if __name__ == '__main__':
    main()
