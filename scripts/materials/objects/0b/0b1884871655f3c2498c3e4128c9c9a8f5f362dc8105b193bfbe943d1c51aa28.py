"""Full approved Bold PGFs with exact approved sample records and native metrics."""
import _ptp_source_config_461353dc2a as _ptp_config
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import re
import struct
from fontTools.ttLib import TTFont
from revision_support import BASE, WORK, REPORT, save, progress
from pgf_native import PGF, bits
from pgf_verify_independent import IndependentPGF
from build_font_preview import pack_table
from build_full_fonts import encode_glyph, raw_record
from build_sharpen_preview import raster_sharp
FONT = Path(_ptp_config.value('input_cd944bb4e8'))
FONT_SHA = '19416064962aa786fe8bac00473d3ad6cbc4a0ff5c8ab852c0e4b1d6c7f320b5'

def required():
    chars = set((BASE / 'text_audit/font_repertoire.txt').read_text('utf-8')) | set('·公主')
    for line in (WORK / 'text_audit/image_translations.jsonl').read_text('utf-8').splitlines():
        chars.update(json.loads(line)['translation'])
    return sorted(chars - set('\r\n\t\x00'))

@lru_cache(maxsize=50000)
def raster(ch, advance):
    return raster_sharp(FONT, ch, -1, advance, 1.0)

def main():
    approval = json.loads((REPORT / '统一字体及图片v5批准记录_20261208.json').read_text('utf-8'))
    assert approval['user_message'] == '可以'
    assert hashlib.sha256(FONT.read_bytes()).hexdigest() == FONT_SHA
    preview = json.loads((WORK / 'uniform_bold_preview_v1/manifest.json').read_text('utf-8'))
    chars = required()
    with TTFont(FONT) as f:
        cmap = f.getBestCmap()
        missing = [c for c in chars if cmap.get(ord(c)) in (None, '.notdef')]
    assert not missing, missing
    out = WORK / 'translated_native/font'
    out.mkdir(parents=True, exist_ok=True)
    reports = []
    progress(f'开始制作4套统一寒蝉Bold锐化全字库：固定译文与图片译文并集{len(chars)}种字符源字体全部覆盖；按已批准样张保留字形记录，中点使用全角步长，其他字距保留。')
    for face in preview['faces']:
        filename = face['original']
        source = PGF(BASE / 'translated_native/font' / filename)
        sample = PGF(Path(face['file']))
        assert hashlib.sha256(Path(face['file']).read_bytes()).hexdigest() == face['sha256']
        records = [raw_record(source, i) for i in range(source.ptr_len)]
        mapping = [i if i < source.ptr_len else None for i in source.char_map]
        used = set()
        metrics = []
        blanks = []
        approved = {r['char']: r for r in face['sample_records']}
        for num, ch in enumerate(chars):
            at = ord(ch) - source.first
            assert 0 <= at < source.map_len, (filename, ch)
            old_index = source.char_map[at]
            old = source.glyphs[old_index] if old_index < source.ptr_len else None
            if old and (not old['w'] * old['h']):
                blanks.append(ch)
                continue
            if old and old_index not in used:
                index = old_index
            else:
                index = len(records)
                records.append(b'')
            used.add(index)
            mapping[at] = index
            advance = (1152, 0) if ch == '·' else old['advance'] if old else (1152, 0)
            if ch in approved:
                si = sample.char_map[at]
                record = raw_record(sample, si)
                mask, g = sample.raster(ch)
                left, top, advance = (g['left'], g['top'], g['advance'])
                assert hashlib.sha256(record).hexdigest() == approved[ch]['record_sha256']
            else:
                mask, left, top = raster(ch, tuple(advance))
                sr = bits(source.font_data, source.char_ptrs[old_index] * 32 + 48, 7) if old else 41
                sid = old['shadow_id'] if old else source.glyph_for('星')['shadow_id']
                record = encode_glyph(mask, left, top, advance, sr, sid)
            assert mask.width <= 32 and mask.height <= 32
            records[index] = record
            metrics.append(dict(char=ch, index=index, size=list(mask.size), left=left, top=top, advance=list(advance), pixels_sha256=hashlib.sha256(mask.tobytes()).hexdigest(), record_sha256=hashlib.sha256(record).hexdigest(), approved_sample=ch in approved))
            if num % 1000 == 0:
                print(filename, num, '/', len(chars), flush=True)
        data = bytearray()
        pointers = []
        for record in records:
            assert record and len(record) % 4 == 0
            pointers.append(len(data) // 4)
            data.extend(record)
        map_bits = max(source.map_bpe, len(records).bit_length())
        ptr_bits = max(source.ptr_bpe, max(pointers).bit_length())
        mapping = [(1 << map_bits) - 1 if v is None else v for v in mapping]
        header = bytearray(source.data[:source.font_data_offset - len(source.ptr_data) - len(source.map_data)])
        struct.pack_into('<I', header, 20, len(records))
        struct.pack_into('<II', header, 24, map_bits, ptr_bits)
        w = max(source.max_w, max((r['size'][0] for r in metrics)))
        h = max(source.max_h, max((r['size'][1] for r in metrics)))
        struct.pack_into('<HH', header, 252, w, h)
        struct.pack_into('<ii', header, 244, max(source.max_size[0], w * 64), max(source.max_size[1], h * 64))
        payload = bytes(header) + pack_table(mapping, map_bits) + pack_table(pointers, ptr_bits) + data
        target = out / filename
        target.write_bytes(payload)
        independent = IndependentPGF(target)
        primary = PGF(target)
        for row in metrics:
            g = independent.glyph(row['char'])
            assert hashlib.sha256(g['image'].tobytes()).hexdigest() == row['pixels_sha256']
            assert (g['left'], g['top'], g['advance']) == (row['left'], row['top'], tuple(row['advance']))
            assert hashlib.sha256(raw_record(primary, row['index'])).hexdigest() == row['record_sha256']
        assert len(payload) < 2359296, (filename, len(payload), 'native font cache')
        report = dict(file=str(target), original=filename, bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest(), required_characters=len(chars), blank_native_controls_preserved=blanks, missing_characters=[], approved_samples_byte_identical=True, independent_readback_all_required=True, native_cache_bytes=2359296, native_cache_headroom=2359296 - len(payload), glyphs=len(records), family='ChillRoundF', weight='Bold', source_font_sha256=FONT_SHA, middle_dot_fullwidth=True, metrics=metrics)
        save(WORK / f"text_audit/font_full_revision_{face['id']}.json", report)
        reports.append({k: v for k, v in report.items() if k != 'metrics'})
        progress(f'{filename}统一Bold全字库完成并独立回读：{len(chars)}种字符，{len(payload):,}字节；已批准样本字节一致，当前已改字体缓存范围内。')
    save(WORK / 'text_audit/full_font_manifest.json', {'required_characters': len(chars), 'fonts': reports, 'runtime_tested': False, 'approval_record': str(REPORT / '统一字体及图片v5批准记录_20261208.json')})
    (WORK / 'text_audit/font_repertoire.txt').write_text(''.join(chars), encoding='utf-8')
if __name__ == '__main__':
    main()
