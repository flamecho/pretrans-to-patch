"""Parse this revision's 16-bit string pool and fixed-record visible text tables."""
import _ptp_source_config_2e42e111e8 as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import struct
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from translation_donor import translation_table, norm

def parse_tables():
    rows = []
    for number in (10, 11, 18, 21, 41):
        blob = (HERE / f'original_members/GAME/script/{number}').read_bytes()
        count, offset = struct.unpack_from('<II', blob)
        assert offset == 8
        if number in (10, 11):
            positions = struct.unpack_from(f'<{count}H', blob, 8)
            start = 8 + count * 2
            assert positions[0] == 0 and list(positions) == sorted(positions)
            for i, relative in enumerate(positions):
                at = start + relative
                end = start + positions[i + 1] if i + 1 < count else len(blob)
                assert blob[end - 1] == 0 and 0 not in blob[at:end - 1]
                rows.append({'file': f'script/{number}', 'row': i, 'column': 'text', 'offset': at, 'capacity': end - at, 'source': blob[at:end - 1].decode('cp932'), 'format': 'u16_relative_pool'})
        else:
            stride = {18: 50, 21: 306, 41: 100}[number]
            assert len(blob) == 8 + count * stride
            fields = {18: [(0, 32, 'title')], 21: [(2, 64, 'title'), (66, 240, 'summary')], 41: [(4, 96, 'message')]}[number]
            for row in range(count):
                for field, capacity, column in fields:
                    at = 8 + row * stride + field
                    raw = blob[at:at + capacity]
                    end = raw.index(0)
                    assert all((value == 255 for value in raw[end + 1:]))
                    rows.append({'file': f'script/{number}', 'row': row, 'column': column, 'offset': at, 'capacity': capacity, 'source': raw[:end].decode('cp932'), 'format': 'fixed_ff_padded'})
    return rows

def main():
    database = Path(_ptp_config.value('input_21898f4f23'))
    exact, normalized = translation_table(database)
    out = []
    counts = Counter()
    for row in parse_tables():
        source = row['source']
        candidate = exact.get(source, set())
        match = 'exact'
        if not candidate:
            candidate = normalized.get(norm(source.replace('#n', '')), set())
            match = 'normalized_soft_marker'
        target = next(iter(candidate)) if len(candidate) == 1 else None
        if not source:
            target, match = ('', 'empty')
        out.append(dict(row, translation=target, candidate_match=match if target is not None else 'unmatched', candidates=sorted(candidate)))
        counts[f"{row['file']}/{row['column']}/total"] += 1
        counts[f"{row['file']}/{row['column']}/matched"] += target is not None
    (HERE / 'reports/table_translation_candidates.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (HERE / 'reports/table_matching_summary.json').write_text(json.dumps(dict(counts), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(counts), ensure_ascii=False, indent=2))
    for file in ('script/10', 'script/18', 'script/21', 'script/41'):
        samples = [row for row in out if row['file'] == file and row['translation'] is None]
        print('UNMATCHED', file, 'count', len(samples))
        for row in samples[:18]:
            print(row['row'], row['column'], repr(row['source']))
if __name__ == '__main__':
    main()
