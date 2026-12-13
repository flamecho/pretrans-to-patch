"""Independent native GOF readback; deliberately does not import the builder."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import struct
ROOT = Path(__file__).resolve().parent
APPROVED_INDEX = {'A': 3, 'B': 7, 'C': 11, 'D': 16, 'SYS': 19}

def fingerprint(data):
    return hashlib.sha256(data).hexdigest()

class Readback:

    def __init__(self, blob):
        self.blob = blob
        assert blob[:4] == b'GOF\x00'
        assert int.from_bytes(blob[24:28], 'little') == len(blob)
        self.record_start = int.from_bytes(blob[28:32], 'little')
        self.count = int.from_bytes(blob[32:36], 'little')
        self.aux = int.from_bytes(blob[40:44], 'little')
        self.limit = int.from_bytes(blob[44:48], 'little')
        self.lookup = int.from_bytes(blob[48:52], 'little')
        self.palette = int.from_bytes(blob[52:56], 'little')
        self.pixels = int.from_bytes(blob[56:60], 'little')
        assert self.record_start == 64
        assert self.record_start + self.count * 24 <= self.aux <= self.lookup
        assert self.lookup + self.limit * 4 == self.palette
        assert self.palette + 64 == self.pixels <= len(blob)
        assert self.limit == 65535
        for cp in range(self.limit):
            assert self.index(cp) < self.count
        for index in range(self.count):
            record = self.record(index)
            length, width, height, offset = (record[1], record[2], record[3], record[7])
            assert length == (width + 1) // 2 * height
            assert self.pixels + offset + length <= len(blob)

    def index(self, cp):
        return int.from_bytes(self.blob[self.lookup + cp * 4:self.lookup + cp * 4 + 4], 'little')

    def record(self, index):
        return struct.unpack('<HHBBbbIIiI', self.record_bytes(index))

    def record_bytes(self, index):
        start = self.record_start + index * 24
        return self.blob[start:start + 24]

    def bitmap(self, index):
        record = self.record(index)
        return self.blob[self.pixels + record[7]:self.pixels + record[7] + record[1]]

def verify(folder: Path, baseline: Path | None=None):
    required = {char for char in (ROOT / 'analysis/final-required-characters.txt').read_text('utf-8-sig') if ord(char) >= 32 and char not in '\r\n\t'}
    mapping = json.loads((ROOT / 'analysis/transport-map.json').read_text('utf-8-sig'))['mapping']
    approvals = json.loads((ROOT / 'analysis/font-approval.json').read_text('utf-8'))['faces']
    samples = {APPROVED_INDEX[item['face']]: Readback(Path(item['approved_sample']).read_bytes()) for item in approvals}
    basic_samples = json.loads((ROOT / 'font_preview/font-preview-manifest.json').read_text('utf-8'))
    sample_chars = basic_samples['extra_native_diagnostic_characters']
    assert len(sample_chars) == 36
    results = []
    build_report = json.loads((folder / 'font-build-report.json').read_text('utf-8'))
    for row in build_report['fonts']:
        index = row['index']
        data = Readback((folder / f'{index:04d}.bin').read_bytes())
        original = Readback((ROOT / f'analysis/unpacked/GOF/{index:04d}.bin').read_bytes())
        assert fingerprint(data.blob) == row['output_sha256']
        assert original.blob[:24] == data.blob[:24]
        assert original.blob[36:40] == data.blob[36:40]
        assert original.blob[60:64] == data.blob[60:64]
        assert original.blob[original.aux:original.lookup] == data.blob[data.aux:data.lookup]
        assert original.blob[original.palette:original.pixels] == data.blob[data.palette:data.pixels]
        for glyph_index in range(original.count):
            old, new = (original.record(glyph_index), data.record(glyph_index))
            assert (old[0], old[6], old[8], old[9]) == (new[0], new[6], new[8], new[9])
            if 57344 <= old[0] < 63744:
                assert old[:7] == new[:7] and old[8:] == new[8:]
                assert original.bitmap(glyph_index) == data.bitmap(glyph_index)
        for char in required:
            glyph_index = data.index(ord(char))
            assert 0 < glyph_index < data.count, (index, char, 'missing')
            record, bitmap = (data.record(glyph_index), data.bitmap(glyph_index))
            assert record[0] == ord(char), (index, char, 'wrong native target')
            assert char.isspace() or any(bitmap), (index, char, 'empty bitmap')
            if record[2] % 2:
                stride = (record[2] + 1) // 2
                assert all((bitmap[(row_index + 1) * stride - 1] & 15 == 0 for row_index in range(record[3])))
        for char, carrier in mapping.items():
            assert carrier not in required or carrier == char
            assert data.index(ord(char)) == data.index(ord(carrier)), (index, char, carrier)
        approved_count = 0
        if index in samples:
            sample = samples[index]
            for char in sample_chars:
                old_index, new_index = (sample.index(ord(char)), data.index(ord(char)))
                assert old_index == new_index
                assert sample.record_bytes(old_index) == data.record_bytes(new_index), (index, char, 'approval record')
                assert sample.bitmap(old_index) == data.bitmap(new_index), (index, char, 'approval bitmap')
                approved_count += 1
            assert data.blob[data.pixels:data.pixels + len(original.blob) - original.pixels] == original.blob[original.pixels:]
        compaction_equal = None
        if baseline is not None:
            before = Readback((baseline / f'{index:04d}.bin').read_bytes())
            assert before.count == data.count
            for glyph_index in range(data.count):
                old, new = (before.record(glyph_index), data.record(glyph_index))
                assert old[:7] == new[:7] and old[8:] == new[8:]
                assert before.bitmap(glyph_index) == data.bitmap(glyph_index), (index, glyph_index, 'compaction bitmap')
            assert before.blob[before.lookup:before.pixels] == data.blob[data.lookup:data.pixels]
            if index in samples:
                assert before.blob == data.blob
            compaction_equal = True
        results.append({'index': index, 'bytes': len(data.blob), 'sha256': fingerprint(data.blob), 'required_glyphs_verified': len(required), 'transport_aliases_verified': len(mapping), 'approved_records_and_bitmaps_verified': approved_count, 'compaction_preserved_all_metrics_and_referenced_bitmaps': compaction_equal})
    assert len(results) == 18
    assert sum((item['approved_records_and_bitmaps_verified'] for item in results)) == 180
    return {'independent_readback': True, 'font_count': len(results), 'fonts': results, 'total_bytes': sum((item['bytes'] for item in results)), 'runtime_tested': False, 'all_required_glyphs_present_and_nonblank': True, 'all_transport_aliases_correct': True, 'all_180_approved_samples_byte_exact': True, 'all_original_glyph_indices_and_opaque_words_preserved': True, 'all_original_private_symbol_records_and_bitmaps_preserved': True, 'all_original_auxiliary_and_palette_bytes_preserved': True}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--folder', type=Path, default=ROOT / 'build/GOF')
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--out', type=Path, default=ROOT / 'analysis/full-font-independent-readback.json')
    args = parser.parse_args()
    report = verify(args.folder, args.baseline)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('font_count', 'total_bytes', 'all_required_glyphs_present_and_nonblank', 'all_180_approved_samples_byte_exact')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
