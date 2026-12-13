"""Write only small, independently decoded PGF samples for revision approval."""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
from functools import lru_cache
import hashlib
import json
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from revision_support import BASE, WORK, REPORT, save, progress
from build_font_preview import pack_table, strip
from build_full_fonts import encode_glyph, raw_record
from pgf_native import PGF, bits
from pgf_verify_independent import IndependentPGF
SHARED = Path(_ptp_config.value('input_fbd152ac9f'))
OUT = WORK / 'sharp_preview_v1'
TEN = '星空月夜心恋世界約束'
EXTRA = '「爱丽丝·利德尔，确定吗？」……——！？0123Ag'

@lru_cache(maxsize=8)
def sharp_vector_font(path):
    return ImageFont.truetype(str(path), 18 * 8)

def raster_sharp(path, char, y_shift, advance, gamma):
    scale = 8
    font = sharp_vector_font(str(path))
    image = Image.new('L', (40 * scale, 44 * scale))
    draw = ImageDraw.Draw(image)
    x_origin, baseline = (8, 27)
    x_shift = (advance[0] / 64 - font.getlength(char) / scale) / 2
    draw.text(((x_origin + x_shift) * scale, (baseline + y_shift) * scale), char, font=font, fill=255, anchor='ls')
    image = image.resize((40, 44), Image.Resampling.BOX)
    values = np.asarray(image, dtype=np.float32) / 255
    if char == '…':
        values = np.minimum(values * 2.1, 1.0)
    values = np.clip((values - 0.5) * 1.28 + 0.5, 0, 1)
    values = values ** gamma
    image = Image.fromarray((np.rint(values * 15) * 17).astype(np.uint8))
    box = image.getbbox()
    assert box and box[0] > 0 and (box[1] > 0) and (box[2] < 40) and (box[3] < 44)
    return (image.crop(box), box[0] - x_origin, baseline - box[1])

def build_sample(face):
    path = BASE / 'translated_native/font' / face['original']
    source = PGF(path)
    font_path = SHARED / face['candidate']
    records = [raw_record(source, i) for i in range(source.ptr_len)]
    mapping = source.char_map[:]
    evidence = []
    for char in sorted(set(TEN + EXTRA)):
        if char == ' ':
            continue
        at = ord(char) - source.first
        index = source.char_map[at]
        assert index < source.ptr_len
        g = source.glyphs[index]
        advance = (1152, 0) if char == '·' else g['advance']
        mask, left, top = raster_sharp(font_path, char, face['y_shift'], advance, face.get('coverage_gamma', 0.72 if face['id'] in ('1', '3') else 1.0))
        record = encode_glyph(mask, left, top, advance, bits(source.font_data, source.char_ptrs[index] * 32 + 48, 7), g['shadow_id'])
        records[index] = record
        evidence.append({'char': char, 'index': index, 'pixels_sha256': hashlib.sha256(mask.tobytes()).hexdigest(), 'record_sha256': hashlib.sha256(record).hexdigest(), 'left': left, 'top': top, 'advance': list(advance), 'size': list(mask.size)})
    font_data = bytearray()
    pointers = []
    for record in records:
        pointers.append(len(font_data) // 4)
        font_data.extend(record)
    header = bytearray(source.data[:source.font_data_offset - len(source.ptr_data) - len(source.map_data)])
    assert max(pointers) < 1 << source.ptr_bpe
    max_w = max(source.max_w, max((row['size'][0] for row in evidence)))
    max_h = max(source.max_h, max((row['size'][1] for row in evidence)))
    struct.pack_into('<HH', header, 252, max_w, max_h)
    struct.pack_into('<ii', header, 244, max(source.max_size[0], max_w * 64), max(source.max_size[1], max_h * 64))
    target = OUT / 'sample_pgf' / face['original']
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(bytes(header) + pack_table(mapping, source.map_bpe) + pack_table(pointers, source.ptr_bpe) + font_data)
    check = IndependentPGF(target)
    for row in evidence:
        glyph = check.glyph(row['char'])
        assert hashlib.sha256(glyph['image'].tobytes()).hexdigest() == row['pixels_sha256']
        assert list(glyph['advance']) == row['advance']
    return (target, evidence)

def paste(sheet, mask, position, scale):
    if scale != 1:
        mask = mask.resize((mask.width * scale, mask.height * scale), Image.Resampling.NEAREST)
    sheet.paste(Image.new('RGB', mask.size, '#18202a'), position, mask)

def main():
    OUT.mkdir(exist_ok=True)
    original = json.loads((BASE / 'font_preview_v2/preview_manifest.json').read_text('utf-8'))
    font = ImageFont.truetype(_ptp_config.value('input_48cde3cf03'), 22)
    small = ImageFont.truetype(_ptp_config.value('input_48cde3cf03'), 17)
    sheet = Image.new('RGB', (1400, 1540), '#f1f0e9')
    draw = ImageDraw.Draw(sheet)
    draw.text((24, 16), '字体锐化样张 · 从实际小样 PGF 独立解码', font=font, fill='#172433')
    draw.text((24, 50), '同字：星空月夜心恋世界約束  |  左侧像素放大 4 倍；右侧为原生位图尺寸', font=small, fill='#455466')
    faces = []
    for number, face in enumerate(original['faces']):
        path, evidence = build_sample(face)
        source = IndependentPGF(BASE / 'native_extract/font' / face['original'])
        before = IndependentPGF(BASE / 'translated_native/font' / face['original'])
        after = IndependentPGF(path)
        y = 88 + number * 348
        draw.rounded_rectangle((16, y, 1384, y + 336), radius=8, fill='white')
        draw.text((30, y + 8), face['id'] + '. ' + face['label'], font=font, fill='#172433')
        for row, (label, native) in enumerate([('原字体', source), ('v0.1.1', before), ('拟用锐化', after)]):
            mask = strip(native, TEN)
            draw.text((32, y + 60 + row * 84), label, font=small, fill='#455466')
            paste(sheet, mask, (160, y + 34 + row * 84), 4)
            paste(sheet, mask, (1130, y + 66 + row * 84), 1)
        faces.append({'id': face['id'], 'file': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'sample_records': evidence, 'source_vector': str(SHARED / face['candidate']), 'style_preserved': True, 'native_advance_preserved_except_fullwidth_middle_dot': True, 'raster': '8x fresh outline -> BOX area -> 1.28 contrast -> native 4bpp; same face gamma'})
    draw.text((24, 1500), 'CPU字形预览，非游戏运行画面。四款字体不变；重栅格化减少浅灰晕边，中点按全角步长写入。', font=small, fill='#455466')
    sheet.save(OUT / '四套字体_锐化前后对比.png')
    punctuation = Image.new('RGB', (1320, 640), '#f1f0e9')
    draw = ImageDraw.Draw(punctuation)
    draw.text((24, 10), '标点、全角中点、数字与实际中文样句 · 锐化小样PGF回读 · 放大2倍', font=font, fill='#172433')
    for i, face in enumerate(original['faces']):
        p = OUT / 'sample_pgf' / face['original']
        draw.text((24, 60 + i * 138), face['id'] + '. ' + face['label'], font=small, fill='#172433')
        mask = strip(IndependentPGF(p), EXTRA)
        paste(punctuation, mask, (24, 86 + i * 138), 2)
    punctuation.save(OUT / '标点与中点_锐化样张.png')
    report = {'sample_ten_characters': TEN, 'sample_only': True, 'font_family_changed': False, 'runtime_tested': False, 'user_approved': False, 'faces': faces}
    save(OUT / 'manifest.json', report)
    durable = REPORT / '修订预览_20261208'
    durable.mkdir(exist_ok=True)
    import shutil
    for name in ['四套字体_锐化前后对比.png', '标点与中点_锐化样张.png', 'manifest.json']:
        shutil.copyfile(OUT / name, durable / name)
    progress(_ptp_config.value('text_data_bff93b17e7'))
if __name__ == '__main__':
    main()
