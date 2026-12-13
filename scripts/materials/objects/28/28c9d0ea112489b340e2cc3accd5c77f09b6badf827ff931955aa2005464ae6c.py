"""Title-scoped surgical visible-field changes; keep commands/assets intact."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import hashlib
import io
import json
import re
from analyze_text_and_fonts import EVENT, ATTR, plain
from native_cp932_codec import NativeCp932Codec
from qpk_codec import build, parse, sha
ROOT = Path(__file__).resolve().parent
TAG = re.compile('\\[/?[a-z]+\\b[^\\]]*\\]', re.I)

def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))

def dump(name, obj):
    (ROOT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

class Encoder:

    def __init__(self):
        self.mapping = load('analysis/transport-map.json')['mapping']
        self.reverse = {v: k for k, v in self.mapping.items()}
        self.native = NativeCp932Codec()

    def encode(self, text):
        pieces = []
        start = 0
        for tag in TAG.finditer(text):
            pieces.append(''.join((self.mapping.get(c, c) for c in text[start:tag.start()])))
            pieces.append(tag.group())
            start = tag.end()
        pieces.append(''.join((self.mapping.get(c, c) for c in text[start:])))
        data = ''.join(pieces).encode('cp932', 'strict')
        actual = self.native.decode(data)
        restored = ''.join((self.reverse.get(c, c) for c in actual))
        assert restored == text, (text, restored)
        return data

def byte_offsets(text):
    offsets = [0]
    for c in text:
        offsets.append(offsets[-1] + len(c.encode('cp932')))
    return offsets

def apply_spans(blob, spans):
    spans = sorted(spans, key=lambda x: x[0])
    cursor = 0
    result = bytearray()
    for start, end, old, new, identity in spans:
        assert cursor <= start <= end <= len(blob), (identity, 'overlap')
        assert blob[start:end].decode('cp932') == old, (identity, 'source_drift')
        result.extend(blob[cursor:start])
        result.extend(new)
        cursor = end
    result.extend(blob[cursor:])
    return bytes(result)

def csv_cells(text):
    """Return exact lexical spans, counting quoted multiline cells as one row."""
    out = {}
    row = 0
    column = 0
    i = 0
    n = len(text)
    while i < n:
        start = i
        if text[i] == '"':
            i += 1
            while i < n:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            assert i <= n
        else:
            while i < n and text[i] not in ',\r\n':
                i += 1
        end = i
        out[row, column] = (start, end)
        if i == n:
            break
        if text[i] == ',':
            column += 1
            i += 1
        else:
            if text[i:i + 2] == '\r\n':
                i += 2
            else:
                i += 1
            row += 1
            column = 0
    return out

def build_ks(encoder):
    rows = load('analysis/translations-wrapped.json')
    grouped = defaultdict(list)
    for row in rows:
        grouped[row['qpi_index']].append(row)
    names = load('display_name_translations.json')
    replacements = {}
    reports = []
    names_used = Counter()
    out = ROOT / 'build/KS'
    out.mkdir(parents=True, exist_ok=True)
    for index, items in grouped.items():
        blob = (ROOT / f'analysis/unpacked/KS/{index:04d}.bin').read_bytes()
        text = blob.decode('cp932')
        offsets = byte_offsets(text)
        assert offsets[-1] == len(blob)
        masked = re.sub('(?m)^[ \\t]*;[^\\r\\n]*', lambda m: ' ' * len(m.group()), text)
        by_offset = {r['source_character_offset']: r for r in items}
        spans = []
        seen = set()
        for match in EVENT.finditer(masked):
            if match.start() not in by_offset:
                continue
            row = by_offset[match.start()]
            seen.add(row['id'])
            target = row['translation_wrapped']
            assert target.replace('\n', '') == row['translation_frozen']
            if row['kind'] == 'message':
                start, end = match.span(2)
                assert text[start:end] == row['source_raw']
                value = '\r\n' + target.replace('\n', '\r\n') + '\r\n'
                spans.append((offsets[start], offsets[end], row['source_raw'], encoder.encode(value), row['id']))
                attr_start = match.start(1)
                attr = text[match.start(1):match.end(1)]
                for nm in re.finditer('\\bname="([^"]*)"', attr, re.I):
                    source = nm[1]
                    assert source in names, (row['id'], source)
                    if source != names[source]:
                        a, b = (attr_start + nm.start(1), attr_start + nm.end(1))
                        spans.append((offsets[a], offsets[b], source, encoder.encode(names[source]), row['id'] + ':name'))
                    names_used[source] += 1
            else:
                attrs = text[match.start(3):match.end(3)]
                word = re.search('\\bword="([^"]*)"', attrs, re.I)
                assert word and word[1] == row['source_raw']
                assert not any((c in target for c in '\n"[]'))
                start = match.start(3) + word.start(1)
                end = match.start(3) + word.end(1)
                spans.append((offsets[start], offsets[end], word[1], encoder.encode(target), row['id']))
        assert seen == {r['id'] for r in items}
        data = apply_spans(blob, spans)
        (out / f'{index:04d}.bin').write_bytes(data)
        replacements[index] = data
        reports.append({'qpi_index': index, 'records': len(items), 'changed_visible_spans': len(spans), 'source_sha256': sha(blob), 'target_sha256': sha(data), 'untouched_bytes_preserved_by_slicing': True})
    dump('analysis/ks-rebuild-report.json', {'scripts': reports, 'record_count': len(rows), 'nameplate_counts': dict(names_used), 'source_unchanged': True, 'runtime_tested': False})
    return replacements

def build_csv(encoder):
    translations = load('table_ui_translations.json')
    grouped = defaultdict(list)
    for row in translations:
        grouped[row['qpi_index']].append(row)
    replacements = {}
    report = []
    out = ROOT / 'build/CSV'
    out.mkdir(parents=True, exist_ok=True)
    for index, items in grouped.items():
        blob = (ROOT / f'analysis/unpacked/CSV/{index:04d}.bin').read_bytes()
        text = blob.decode('cp932')
        offsets = byte_offsets(text)
        cells = csv_cells(text)
        parsed = list(csv.reader(io.StringIO(text, newline='')))
        spans = []
        expected = [r.copy() for r in parsed]
        for row in items:
            a, b = (row['source_row'], row['source_column'])
            assert parsed[a][b] == row['source'], (row['id'], parsed[a][b])
            start, end = cells[a, b]
            quoted = '"' + row['translation'].replace('"', '""') + '"'
            spans.append((offsets[start], offsets[end], text[start:end], encoder.encode(quoted), row['id']))
            expected[a][b] = row['translation']
        data = apply_spans(blob, spans)
        restored = ''.join((encoder.reverse.get(c, c) for c in encoder.native.decode(data)))
        actual = list(csv.reader(io.StringIO(restored, newline='')))
        for row in items:
            assert actual[row['source_row']][row['source_column']] == row['translation']
        raw_actual = list(csv.reader(io.StringIO(data.decode('cp932'), newline='')))
        target_coordinates = {(x['source_row'], x['source_column']) for x in items}
        assert len(raw_actual) == len(parsed)
        for y, cells_row in enumerate(parsed):
            assert len(cells_row) == len(raw_actual[y])
            for x, val in enumerate(cells_row):
                if (y, x) not in target_coordinates:
                    assert raw_actual[y][x] == val
        (out / f'{index:04d}.bin').write_bytes(data)
        replacements[index] = data
        report.append({'qpi_index': index, 'translated_cells': len(items), 'source_sha256': sha(blob), 'target_sha256': sha(data), 'all_other_cells_unchanged': True})
    dump('analysis/csv-rebuild-report.json', report)
    return replacements

def main():
    encoder = Encoder()
    ks = build_ks(encoder)
    tables = build_csv(encoder)
    from mahou_akb import rebuild_akb
    akb_source = (ROOT / 'analysis/unpacked/KS/0001.bin').read_bytes()
    ks[1], akb_report = rebuild_akb(akb_source, ks)
    (ROOT / 'build/KS/0001.bin').write_bytes(ks[1])
    dump('analysis/akb-rebuild-report.json', akb_report)
    fonts = {int(p.stem): p.read_bytes() for p in (ROOT / 'build/GOF').glob('*.bin')}
    all_reports = {}
    target = ROOT / 'build/DATA'
    target.mkdir(exist_ok=True)
    for pack, replacements in [('KS', ks), ('CSV', tables), ('GOF', fonts)]:
        index = (ROOT / f'source/DATA/{pack}.QPI').read_bytes()
        data = (ROOT / f'source/DATA/{pack}.QPK').read_bytes()
        new_index, new_data, report = build(index, data, replacements)
        (target / f'{pack}.QPI').write_bytes(new_index)
        (target / f'{pack}.QPK').write_bytes(new_data)
        all_reports[pack] = report
    dump('analysis/container-rebuild-report.json', all_reports)
    print(json.dumps({k: {'members': len(v), 'changed': sum((x['changed'] for x in v))} for k, v in all_reports.items()}, indent=2))
if __name__ == '__main__':
    main()
