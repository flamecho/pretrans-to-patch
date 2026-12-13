"""Build SAMPLE-ONLY PGFs and render independently decoded comparison sheets.

This does not write game assets, ISOs or release payloads. Unknown glyph records
and header fields are retained; only small preview character records are baked.
"""
import _ptp_source_config_461353dc2a as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
from functools import lru_cache
import hashlib
import json
import struct
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from pgf_native import PGF, bits
from pgf_verify_independent import IndependentPGF
WORK = Path(__file__).resolve().parent
SHARED = Path(_ptp_config.value('input_2d56201a49'))
OUT = WORK / 'font_preview'
SAMPLE = '星空月夜心恋世界約束'
EXTRA = '「星空、世界……」――！？0123Ag'
FACES = [{'id': '1', 'original': 'FOTTsukuMinPr5ND.PGF', 'style': '明朝／宋体', 'candidate': 'source-han-serif/SourceHanSerifSC-Regular.otf', 'label': '思源宋体 Regular', 'y_shift': 0}, {'id': '2', 'original': 'FOTTsukuGoProB.PGF', 'style': '黑体', 'candidate': 'source-han-sans/SourceHanSansSC-Medium.otf', 'label': '思源黑体 Medium', 'y_shift': 0}, {'id': '3', 'original': 'FOTTsukuBRdGothicStdB.PGF', 'style': '圆体', 'candidate': 'chill-round-v3.200/ChillRoundFRegular.otf', 'label': '寒蝉全圆体 Regular', 'y_shift': -1}, {'id': '4', 'original': 'FOTSlumpStdDB.PGF', 'style': 'POP 粗体', 'candidate': 'source-han-sans/SourceHanSansSC-Heavy.otf', 'label': '思源黑体 Heavy', 'y_shift': 0}]

class BitWriter:

    def __init__(self):
        self.data = bytearray()
        self.pos = 0

    def put(self, value, count):
        value &= (1 << count) - 1
        while len(self.data) * 8 < self.pos + count:
            self.data.append(0)
        for i in range(count):
            if value & 1 << i:
                self.data[(self.pos + i) // 8] |= 1 << (self.pos + i) % 8
        self.pos += count

def pack_table(values, width):
    w = BitWriter()
    for value in values:
        assert 0 <= value < 1 << width
        w.put(value, width)
    while len(w.data) % 4:
        w.data.append(0)
    return bytes(w.data)

def record_from_mask(mask, left, top, advance, native):
    assert 0 < mask.width < 128 and 0 < mask.height < 128
    assert -64 <= left < 64 and -64 <= top < 64
    values = [v // 17 for v in mask.tobytes()]
    assert all((v % 17 == 0 for v in mask.tobytes()))
    w = BitWriter()
    w.put(0, 14)
    w.put(mask.width, 7)
    w.put(mask.height, 7)
    w.put(left, 7)
    w.put(top, 7)
    w.put(1, 6)
    start = native['record_start']
    w.put(bits(native['font_data'], start + 48, 7), 7)
    w.put(native['glyph']['shadow_id'], 9)
    metrics = ((mask.width * 64, mask.height * 64), (left * 64, 0), (top * 64, 0), advance)
    for pair in metrics:
        for value in pair:
            w.put(value, 32)
    for start in range(0, len(values), 8):
        block = values[start:start + 8]
        w.put(16 - len(block), 4)
        for value in block:
            w.put(value, 4)
    assert len(w.data) < 1 << 14
    size = len(w.data)
    first = int.from_bytes(w.data[:2], 'little')
    w.data[:2] = (first & 49152 | size).to_bytes(2, 'little')
    while len(w.data) % 4:
        w.data.append(0)
    return bytes(w.data)

@lru_cache(maxsize=16)
def source_face(path, pixels):
    return ImageFont.truetype(str(path), pixels)

def raster_candidate(path, char, y_shift, advance, coverage_gamma=1.0):
    scale = 8
    font = source_face(str(path), 18 * scale)
    im = Image.new('L', (40 * scale, 44 * scale))
    draw = ImageDraw.Draw(im)
    x_origin, baseline = (8, 27)
    natural_advance = font.getlength(char) / scale
    x_shift = (advance[0] / 64 - natural_advance) / 2
    draw.text(((x_origin + x_shift) * scale, (baseline + y_shift) * scale), char, font=font, fill=255, anchor='ls')
    im = im.resize((40, 44), Image.Resampling.LANCZOS)
    im = im.point(lambda x: max(0, min(15, round(x / 17))) * 17)
    if coverage_gamma != 1.0:
        assert 0 < coverage_gamma <= 1.0
        im = im.point(lambda value: round((value / 255) ** coverage_gamma * 15) * 17)
    box = im.getbbox()
    assert box, (path, char, 'blank glyph')
    assert box[0] > 0 and box[1] > 0 and (box[2] < im.width) and (box[3] < im.height)
    return (im.crop(box), box[0] - x_origin, baseline - box[1])

def write_sample(original, face, candidate_chars):
    f = PGF(original)
    assert f.revision == 2 and f.shadow_len == 0
    candidate = SHARED / face['candidate']
    with TTFont(candidate) as tt:
        cm = tt.getBestCmap()
        assert all((ord(c) in cm and cm[ord(c)] != '.notdef' for c in candidate_chars))
    replacement, evidence = ({}, [])
    for char in sorted(set(candidate_chars)):
        g = f.glyph_for(char)
        assert g is not None, (char, 'Preview must use a real original mapping')
        index = f.char_map[ord(char) - f.first]
        mask, left, top = raster_candidate(candidate, char, face['y_shift'], g['advance'], face.get('coverage_gamma', 1.0))
        assert mask.width <= f.max_w and mask.height <= f.max_h, (char, mask.size, f.max_w, f.max_h)
        replacement[index] = record_from_mask(mask, left, top, g['advance'], {'record_start': f.char_ptrs[index] * 32, 'font_data': f.font_data, 'glyph': g})
        evidence.append({'char': char, 'index': index, 'mask_sha256': hashlib.sha256(mask.tobytes()).hexdigest(), 'width': mask.width, 'height': mask.height, 'left': left, 'top': top, 'advance': g['advance'], 'record_sha256': hashlib.sha256(replacement[index]).hexdigest()})
    data = bytearray()
    ptrs = []
    for i, ptr in enumerate(f.char_ptrs):
        ptrs.append(len(data) // 4)
        if i in replacement:
            data.extend(replacement[i])
        else:
            end = f.char_ptrs[i + 1] * 4 if i + 1 < len(f.char_ptrs) else len(f.font_data)
            data.extend(f.font_data[ptr * 4:end])
    assert ptrs[-1] < 1 << f.ptr_bpe
    pointer_bytes = pack_table(ptrs, f.ptr_bpe)
    assert len(pointer_bytes) == len(f.ptr_data)
    result = f.data[:f.ptr_table_offset] + pointer_bytes + data
    target = OUT / 'sample_pgf' / face['original']
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(result)
    independent = IndependentPGF(target)
    primary = PGF(target)
    for row in evidence:
        im, g = primary.raster(row['char'])
        checked = independent.glyph(row['char'])
        assert im.tobytes() == checked['image'].tobytes()
        assert hashlib.sha256(im.tobytes()).hexdigest() == row['mask_sha256']
        assert (g['left'], g['top'], g['advance']) == (row['left'], row['top'], tuple(row['advance']))
    for i in range(len(f.char_ptrs)):
        if i not in replacement:
            begin = independent.pointers[i]
            end = independent.pointers[i + 1] if i + 1 < independent.ptr_len else len(independent.bitmap_data)
            source_begin = f.char_ptrs[i] * 4
            source_end = f.char_ptrs[i + 1] * 4 if i + 1 < f.ptr_len else len(f.font_data)
            assert independent.bitmap_data[begin:end] == f.font_data[source_begin:source_end]
    return (target, evidence)

def strip(font, text):
    pen = 3.0
    placements = []
    for char in text:
        g = font.glyph(char)
        assert g is not None, char
        placements.append((round(pen + g['left']), 22 - g['top'], g['image']))
        pen += g['advance'][0] / 64
    im = Image.new('L', (round(pen) + 3, 29))
    for x, y, glyph in placements:
        im.paste(glyph, (x, y))
    return im

def paste_mask(sheet, mask, pos, scale=1):
    if scale != 1:
        mask = mask.resize((mask.width * scale, mask.height * scale), Image.Resampling.NEAREST)
    sheet.paste(Image.new('RGB', mask.size, '#16202a'), pos, mask)

def main(revision_label=''):
    OUT.mkdir(exist_ok=True)
    main = Image.new('RGB', (1340, 1360), '#f3f2ed')
    draw = ImageDraw.Draw(main)
    punctuation = Image.new('RGB', (1340, 1040), '#f3f2ed')
    pd = ImageDraw.Draw(punctuation)
    labels = ImageFont.truetype(_ptp_config.value('input_0b4e7e586c'), 23)
    small = ImageFont.truetype(_ptp_config.value('input_0b4e7e586c'), 18)
    title = '玩具箱之国的爱丽丝 PSP · 实际 PGF 十字对比'
    if revision_label:
        title += ' · ' + revision_label
    draw.text((28, 20), title, font=labels, fill='#172433')
    draw.text((28, 60), '同字：星空月夜心恋世界約束   |   左：像素放大 4 倍   右：原生位图尺寸', font=small, fill='#455466')
    pd.text((28, 20), '标点与数字检查 · 同一基线／保留原生字距 · PGF 解码后放大 3 倍', font=labels, fill='#172433')
    audit = []
    for i, face in enumerate(FACES):
        source = WORK / 'native_extract/font' / face['original']
        target, records = write_sample(source, face, SAMPLE + EXTRA)
        original = IndependentPGF(source)
        candidate = IndependentPGF(target)
        y = 112 + i * 296
        draw.rounded_rectangle((20, y, 1320, y + 280), radius=9, fill='#ffffff')
        draw.text((34, y + 9), f"{face['id']}. {face['style']}  →  {face['label']}", font=labels, fill='#172433')
        draw.text((34, y + 44), face['original'], font=small, fill='#6b7785')
        a, b = (strip(original, SAMPLE), strip(candidate, SAMPLE))
        draw.text((38, y + 91), '原版', font=labels, fill='#3a4a5b')
        draw.text((38, y + 193), '拟用中文', font=labels, fill='#3a4a5b')
        paste_mask(main, a, (190, y + 67), 4)
        paste_mask(main, b, (190, y + 168), 4)
        paste_mask(main, a, (1020, y + 105))
        paste_mask(main, b, (1020, y + 207))
        py = 70 + i * 232
        pd.rounded_rectangle((20, py, 1320, py + 218), radius=9, fill='#ffffff')
        pd.text((34, py + 8), f"{face['id']}. {face['style']} → {face['label']}", font=labels, fill='#172433')
        pd.text((38, py + 70), '原版', font=small, fill='#3a4a5b')
        pd.text((38, py + 150), '拟用', font=small, fill='#3a4a5b')
        paste_mask(punctuation, strip(original, EXTRA), (140, py + 36), 3)
        paste_mask(punctuation, strip(candidate, EXTRA), (140, py + 115), 3)
        audit.append(dict(face, source=str(source), sample_font=str(target), sample_font_sha256=hashlib.sha256(target.read_bytes()).hexdigest(), sample_records=records, native_cjk_advance=18, raster_em_px=18, supersampling=8, quantization='linear 4-bit coverage', independently_verified=True))
    draw.text((28, 1318), 'CPU 原生字形预览：候选已写入小样 PGF 后独立解码；颜色为统一对比色，非游戏运行截图。', font=small, fill='#455466')
    main.save(OUT / '字体对比_四套原生PGF.png')
    pd.text((28, 1007), 'CPU 字形对比，非游戏截图。数字与拉丁字母采用原版各自的比例字距。', font=small, fill='#455466')
    punctuation.save(OUT / '标点数字_原生PGF.png')
    records = [json.loads(line) for line in (WORK / 'text_audit/display_records.jsonl').read_text(encoding='utf-8').splitlines()]
    required = set(''.join((row['translation_candidate'] for row in records))) - set('\n\r\t')
    for row in audit:
        path = SHARED / row['candidate']
        with TTFont(path) as tt:
            cm = tt.getBestCmap()
            missing = [c for c in sorted(required) if ord(c) not in cm or cm[ord(c)] == '.notdef']
        row.update(candidate_source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(), checked_translation_characters=len(required), missing_translation_characters=missing, license='SIL Open Font License 1.1', full_game_coverage_final=False)
    manifest = {'updated_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'revision_label': revision_label, 'font_preview_approved': False, 'patch_production_started': False, 'runtime_tested': False, 'preview_scope': 'sample PGF records only; all other glyph records retained byte-identical', 'online_verification_this_turn': False, 'network_note': 'Official-source search and direct GitHub retrieval failed; licensed shared caches reused.', 'coverage_scope': 'Current scenario translation candidates, not final system/UI supplements or custom name input', 'sample_ten_characters': SAMPLE, 'faces': audit}
    (OUT / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Preview:', OUT / '字体对比_四套原生PGF.png')
    print('Coverage:', [(r['label'], r['checked_translation_characters'], r['missing_translation_characters']) for r in audit])
if __name__ == '__main__':
    main()
