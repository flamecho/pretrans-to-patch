"""Build the approved faces, retaining native glyph indices and sample records."""
import _ptp_source_config_a7e7690570 as _ptp_config
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
import re
import struct
import time
from fontTools.ttLib import TTFont
from build_font_preview import BitWriter, pack_table, raster_candidate
from build_native_ui import TRANSLATIONS
from pgf_native import PGF, bits
from pgf_verify_independent import IndependentPGF
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_76eb30c28c'))
SHARED = Path(_ptp_config.value('input_1fdf9a90cd'))
OUT = WORK / 'translated_native/font'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def encode_rle(writer, values):
    """Minimal nibble-cost packets for this bounded 4bpp RLE grammar."""
    n = len(values)
    costs, steps = ([0] * (n + 1), [None] * n)
    for i in range(n - 1, -1, -1):
        best, selected = (10 ** 9, None)
        for length in range(1, min(8, n - i) + 1):
            cost = 1 + length + costs[i + length]
            if cost < best:
                best, selected = (cost, ('literal', length))
            if all((values[i + j] == values[i] for j in range(length))):
                cost = 2 + costs[i + length]
                if cost <= best:
                    best, selected = (cost, ('repeat', length))
        costs[i], steps[i] = (best, selected)
    i = 0
    while i < n:
        kind, length = steps[i]
        if kind == 'repeat':
            writer.put(length - 1, 4)
            writer.put(values[i], 4)
        else:
            writer.put(16 - length, 4)
            for value in values[i:i + length]:
                writer.put(value, 4)
        i += length

def encode_glyph(mask, left, top, advance, shadow_raw, shadow_id):
    width, height = mask.size
    assert 0 < width < 128 and 0 < height < 128 and (-64 <= left < 64) and (-64 <= top < 64)
    writer = BitWriter()
    for value, count in [(0, 14), (width, 7), (height, 7), (left, 7), (top, 7), (1, 6), (shadow_raw, 7), (shadow_id, 9)]:
        writer.put(value, count)
    for pair in ((width * 64, height * 64), (left * 64, 0), (top * 64, 0), advance):
        for value in pair:
            writer.put(value, 32)
    values = [value // 17 for value in mask.tobytes()]
    assert all((value % 17 == 0 for value in mask.tobytes()))
    encode_rle(writer, values)
    length = len(writer.data)
    assert length < 1 << 14
    first = int.from_bytes(writer.data[:2], 'little')
    writer.data[:2] = (first & 49152 | length).to_bytes(2, 'little')
    while len(writer.data) % 4:
        writer.data.append(0)
    return bytes(writer.data)

def raw_record(font, index):
    start = font.char_ptrs[index] * 4
    end = font.char_ptrs[index + 1] * 4 if index + 1 < font.ptr_len else len(font.font_data)
    return font.font_data[start:end]

def required_characters(preview):
    parts = []
    for line in (WORK / 'text_audit/scenario_wording_frozen.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        parts.append(re.sub('\\[[^\\]]*\\]', '', row['target_styled']))
    for line in (WORK / 'text_audit/ui_translations.jsonl').read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        parts.append(re.sub('\\[[^\\]]*\\]', '', row['translation']))
    parts.extend(TRANSLATIONS.values())
    parts.append(preview['sample_ten_characters'])
    parts.extend((''.join((r['char'] for r in face['sample_records'])) for face in preview['faces']))
    chars = sorted(set(''.join(parts)) - set('\r\n\t\x00'))
    assert all((0 < ord(c) <= 65512 for c in chars))
    return chars

def main():
    approval = json.loads((REPORT / '字体批准记录_v2.json').read_text(encoding='utf-8'))
    manifest_path = WORK / 'font_preview_v2/preview_manifest.json'
    assert digest(manifest_path.read_bytes()) == approval['manifest_sha256']
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    required = required_characters(manifest)
    OUT.mkdir(parents=True, exist_ok=True)
    reports = []
    for face in manifest['faces']:
        source_path = WORK / 'native_extract/font' / face['original']
        source = PGF(source_path)
        sample = PGF(face['sample_font'])
        font_path = SHARED / face['candidate']
        assert digest(font_path.read_bytes()) == face['candidate_source_sha256']
        with TTFont(font_path) as tt:
            cm = tt.getBestCmap()
            missing = [c for c in required if ord(c) not in cm or cm[ord(c)] == '.notdef']
        assert not missing, (face['id'], missing)
        glyph_records = [raw_record(source, i) for i in range(source.ptr_len)]
        mapping = [index if index < source.ptr_len else None for index in source.char_map]
        source_missing = (1 << source.map_bpe) - 1
        used = {}
        sample_chars = {r['char'] for r in face['sample_records']}
        order = sorted(required, key=lambda c: (c not in sample_chars, ord(c)))
        metrics = []
        blank_retained = []
        for number, char in enumerate(order):
            at = ord(char) - source.first
            old_index = source.char_map[at]
            existing = old_index < source.ptr_len
            old_glyph = source.glyphs[old_index] if existing else None
            if old_glyph and (not old_glyph['w'] * old_glyph['h']):
                blank_retained.append(char)
                continue
            if existing and old_index not in used:
                index = old_index
            else:
                index = len(glyph_records)
                glyph_records.append(b'')
            used[index] = char
            mapping[at] = index
            if char in sample_chars:
                sample_index = sample.char_map[at]
                record = raw_record(sample, sample_index)
                mask, g = sample.raster(char)
                left, top, advance = (g['left'], g['top'], g['advance'])
            else:
                advance = old_glyph['advance'] if existing else (1152, 0)
                mask, left, top = raster_candidate(font_path, char, face['y_shift'], advance, face['coverage_gamma'])
                assert mask.width <= 32 and mask.height <= 32, (face['id'], char, mask.size)
                if existing:
                    shadow_raw = bits(source.font_data, source.char_ptrs[old_index] * 32 + 48, 7)
                    shadow_id = old_glyph['shadow_id']
                else:
                    exemplar = source.glyph_for('星')
                    shadow_raw, shadow_id = (41, exemplar['shadow_id'])
                record = encode_glyph(mask, left, top, advance, shadow_raw, shadow_id)
            glyph_records[index] = record
            metrics.append({'char': char, 'index': index, 'width': mask.width, 'height': mask.height, 'left': left, 'top': top, 'advance': advance, 'pixels_sha256': digest(mask.tobytes()), 'record_sha256': digest(record), 'approved_sample': char in sample_chars})
            if number % 800 == 0:
                print(face['id'], number, '/', len(order), flush=True)
        font_data = bytearray()
        pointers = []
        for record in glyph_records:
            assert record and len(record) % 4 == 0
            pointers.append(len(font_data) // 4)
            font_data.extend(record)
        map_bits = max(source.map_bpe, len(glyph_records).bit_length())
        pointer_bits = max(source.ptr_bpe, max(pointers).bit_length())
        assert map_bits <= 16 and pointer_bits <= 32
        mapping = [(1 << map_bits) - 1 if value is None else value for value in mapping]
        header = bytearray(source.data[:source.font_data_offset - len(source.ptr_data) - len(source.map_data)])
        struct.pack_into('<I', header, 20, len(glyph_records))
        struct.pack_into('<II', header, 24, map_bits, pointer_bits)
        max_w = max(source.max_w, max((row['width'] for row in metrics)))
        max_h = max(source.max_h, max((row['height'] for row in metrics)))
        struct.pack_into('<HH', header, 252, max_w, max_h)
        struct.pack_into('<ii', header, 244, max(source.max_size[0], max_w * 64), max(source.max_size[1], max_h * 64))
        payload = bytes(header) + pack_table(mapping, map_bits) + pack_table(pointers, pointer_bits) + bytes(font_data)
        target = OUT / face['original']
        target.write_bytes(payload)
        independent = IndependentPGF(target)
        primary = PGF(target)
        for row in metrics:
            glyph = independent.glyph(row['char'])
            assert glyph is not None
            assert digest(glyph['image'].tobytes()) == row['pixels_sha256']
            assert (glyph['left'], glyph['top'], glyph['advance']) == (row['left'], row['top'], tuple(row['advance']))
            assert digest(raw_record(primary, row['index'])) == row['record_sha256']
            if row['approved_sample']:
                assert raw_record(primary, row['index']) == raw_record(sample, sample.char_map[ord(row['char']) - sample.first])
        untouched = 0
        for i in range(source.ptr_len):
            if i not in used:
                assert raw_record(source, i) == raw_record(primary, i)
                untouched += 1
        report = {'id': face['id'], 'file': str(target), 'source_sha256': digest(source_path.read_bytes()), 'sha256': digest(payload), 'bytes': len(payload), 'glyphs': len(glyph_records), 'old_glyphs': source.ptr_len, 'required_characters': len(required), 'blank_retained': blank_retained, 'map_bits': map_bits, 'pointer_bits': pointer_bits, 'unchanged_native_glyph_records': untouched, 'max_bitmap_bounds_before': [source.max_w, source.max_h], 'max_bitmap_bounds_after': [max_w, max_h], 'approved_samples_byte_identical': True, 'all_required_rasters_independently_read_back': True, 'face': face, 'metrics': metrics}
        reports.append(report)
        (WORK / f"text_audit/font_full_{face['id']}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print('COMPLETED', face['id'], len(payload), len(glyph_records), pointer_bits, flush=True)
    (WORK / 'text_audit/font_repertoire.txt').write_text(''.join(required), encoding='utf-8')
    (WORK / 'text_audit/full_font_manifest.json').write_text(json.dumps({'required_characters': len(required), 'runtime_tested': False, 'approval_record': str(REPORT / '字体批准记录_v2.json'), 'fonts': [{k: v for k, v in r.items() if k != 'metrics'} for r in reports]}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    main()
