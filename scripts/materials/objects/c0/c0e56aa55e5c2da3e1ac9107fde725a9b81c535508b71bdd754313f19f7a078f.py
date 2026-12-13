"""Independent staged/ZIP resource readback for PCSG00580.

Does not import qpk_codec or build_translated_resources. Container records,
native CP932 table decoding, visible spans, and CSV lexical spans are read here.
Font raster and SELF validity have separate title-specific verifiers.
"""
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
import argparse
import csv
import hashlib
import io
import json
import re
import struct
import zipfile
import zlib
ROOT = Path(__file__).resolve().parent
ELF_SHA256 = '1a042f545caf4bb34925d16a8c99758d788b647c476ad0ae422634b86470298f'
EVENT = re.compile('\\[message\\b([^\\]]*)\\](.*?)\\[/message\\]|\\[select\\b([^\\]]*)\\]', re.I | re.S)
NAME = re.compile('\\bname="([^\\"]*)"', re.I)
WORD = re.compile('\\bword="([^\\"]*)"', re.I)
INLINE = re.compile('\\[/?[a-z]+\\b[^\\]]*\\]', re.I)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))

class NativeInputDecoder:
    """Separate implementation of this ELF's 4D97A/4DAF2 reader path."""

    def __init__(self, reverse_transport):
        self.reverse = reverse_transport
        elf = (ROOT / 'analysis/eboot.original.elf').read_bytes()
        require(sha256(elf) == ELF_SHA256, 'Native character table source ELF differs')
        phoff = int.from_bytes(elf[28:32], 'little')
        phsize = int.from_bytes(elf[42:44], 'little')
        phcount = int.from_bytes(elf[44:46], 'little')
        self.regions = []
        for number in range(phcount):
            values = struct.unpack_from('<8I', elf, phoff + number * phsize)
            if values[0] == 1:
                self.regions.append((values[2], elf[values[1]:values[1] + values[4]]))
        self.table = self.read_va(2164896840, 60 * 188 * 2)

    def read_va(self, address, size):
        for base, data in self.regions:
            delta = address - base
            if 0 <= delta and delta + size <= len(data):
                return data[delta:delta + size]
        raise ValueError(f'Unmapped native character table: {address:08x}')

    def halfwidth(self, address):
        return int.from_bytes(self.read_va(address, 2), 'little')

    def decode(self, raw):
        out, cursor = ([], 0)
        while cursor < len(raw):
            first = raw[cursor]
            require(first != 0, 'NUL in a visible field')
            if 161 <= first <= 223:
                following = raw[cursor + 1] if cursor + 1 < len(raw) else 0
                candidate = 0
                if following in (222, 223):
                    base = 2164924468 if following == 222 else 2164924594
                    candidate = self.halfwidth(base + first * 2)
                if candidate:
                    packed = candidate
                    cursor += 2
                else:
                    packed = self.halfwidth(2164924342 + first * 2)
                    cursor += 1
            elif 129 <= first <= 159 or 224 <= first <= 252:
                require(cursor + 1 < len(raw), 'Truncated native CP932 visible field')
                packed = first * 256 + raw[cursor + 1]
                cursor += 2
            else:
                packed = first
                cursor += 1
            if packed <= 127:
                codepoint = packed
            elif 161 <= packed <= 223:
                codepoint = packed + 65216
            else:
                lead, trail = divmod(packed, 256)
                require((129 <= lead <= 159 or 224 <= lead <= 252) and (64 <= trail <= 126 or 128 <= trail <= 252), f'Invalid native CP932 packed unit: {packed:04x}')
                row = lead - (129 if lead < 160 else 193)
                column = trail - (64 if trail < 127 else 65)
                offset = 2 * (188 * row + column)
                codepoint = int.from_bytes(self.table[offset:offset + 2], 'little')
                require(codepoint or packed == 33196, f'Native Unicode table has no character for {packed:04x}')
                codepoint = codepoint or 12307
            require(codepoint != 0, 'Native visible field would terminate unexpectedly')
            char = chr(codepoint)
            out.append(self.reverse.get(char, char))
        return ''.join(out)

def read_container(index, package):
    """Independent QPI/CZL reader; returns all live and sentinel records."""
    require(index[:4] == b'QPI\x00' and package[:4] == b'QPK\x00', 'Wrong native container signatures')
    require(len(index) >= 20 and len(package) >= 20, 'Truncated container header')
    require(index[4:20] == package[4:20], 'QPI/QPK revision headers differ')
    last_id = int.from_bytes(index[4:8], 'little')
    require(len(index) == 20 + 8 * (last_id + 1), 'QPI record count/extent differs')
    records = []
    previous_end = 20
    for number in range(last_id + 1):
        entry = index[20 + number * 8:28 + number * 8]
        offset = int.from_bytes(entry[:4], 'little')
        flags = int.from_bytes(entry[4:], 'little')
        active = flags != 0 and (not bool(flags & 2147483648))
        record = {'index': number, 'flags': flags, 'live': active}
        if not active:
            require(offset == previous_end, f'Sentinel {number} does not point to prior stored end')
            records.append(record)
            continue
        require(offset >= previous_end and offset % 2048 == 0, f'Member {number} offset is unaligned/overlapping')
        require(offset <= len(package) and (not any(package[previous_end:offset])), f'Member {number} padding is not empty')
        length = flags & 1073741823
        if flags & 1073741824:
            require(package[offset:offset + 4] == b'CZL\x00', f'Member {number} missing CZL')
            require(offset + 12 <= len(package), 'Truncated CZL header')
            packed_size, raw_size = struct.unpack_from('<II', package, offset + 4)
            require(raw_size == length, 'CZL/QPI uncompressed lengths differ')
            end = offset + 12 + packed_size
            require(end <= len(package), 'CZL extends outside QPK')
            inflater = zlib.decompressobj()
            raw = inflater.decompress(package[offset + 12:end])
            raw += inflater.flush()
            require(inflater.eof and (not inflater.unused_data) and (not inflater.unconsumed_tail), 'CZL stream extent/trailer differs')
        else:
            end = offset + length
            require(end <= len(package), 'Raw member extends outside QPK')
            raw = package[offset:end]
        require(len(raw) == length, f'Member {number} uncompressed length differs')
        record.update(raw=raw, stored=package[offset:end])
        records.append(record)
        previous_end = end
    require(previous_end == len(package), 'QPK has unparsed trailing data')
    return records

class Payload:

    def __init__(self, path):
        self.path = Path(path)
        self.zip = None
        if self.path.is_file():
            self.zip = zipfile.ZipFile(self.path)
            names = self.zip.namelist()
            require(len(names) == len(set(names)), 'ZIP contains duplicate paths')
            for name in names:
                part = PurePosixPath(name)
                require(not part.is_absolute() and '..' not in part.parts and ('\\' not in name), 'ZIP has an unsafe member path')
            require(self.zip.testzip() is None, 'ZIP CRC check failed')
            roots = [name[:-len('DATA/KS.QPI')] for name in names if name.upper().endswith('DATA/KS.QPI')]
            require(len(roots) == 1, 'ZIP must contain one exact DATA/KS.QPI payload')
            self.prefix = roots[0]
        else:
            require(self.path.is_dir(), f'Payload directory not found: {self.path}')
            if (self.path / 'KS.QPI').is_file() and self.path.name.upper() == 'DATA':
                self.path = self.path.parent
            roots = [p.parent.parent for p in self.path.rglob('KS.QPI') if p.parent.name.upper() == 'DATA']
            require(len(roots) == 1, f'Need one DATA/KS.QPI under payload: {self.path}')
            self.path = roots[0]
            self.prefix = ''

    def read(self, name):
        if self.zip is not None:
            return self.zip.read(self.prefix + name)
        return (self.path / name).read_bytes()

def cp932_offsets(text):
    positions, total = ([0], 0)
    for char in text:
        total += len(char.encode('cp932', errors='strict'))
        positions.append(total)
    return positions

def events(raw):
    text = raw.decode('cp932', errors='strict')
    masked = re.sub('(?m)^[ \\t]*;[^\\r\\n]*', lambda match: ' ' * len(match[0]), text)
    return (text, cp932_offsets(text), list(EVENT.finditer(masked)))

def undo_exact_spans(target, spans, original, identity):
    cursor, restored = (0, bytearray())
    for start, stop, source in sorted(spans):
        require(cursor <= start <= stop <= len(target), f'Overlapping visible spans: {identity}')
        restored.extend(target[cursor:start])
        restored.extend(source)
        cursor = stop
    restored.extend(target[cursor:])
    require(bytes(restored) == original, f'Non-visible lexical/source bytes changed: {identity}')

def verify_script(index, original, target, expected_rows, names, decoder):
    source_text, source_positions, source_events = events(original)
    target_text, target_positions, target_events = events(target)
    require(len(source_events) == len(target_events), f'KS:{index} event count changed')
    by_offset = {row['source_character_offset']: row for row in expected_rows}
    require(len(by_offset) == len(expected_rows), f'KS:{index} duplicate ledger positions')
    undo, found, name_count = ([], set(), 0)
    for number, (before, after) in enumerate(zip(source_events, target_events), 1):
        require((before[3] is None) == (after[3] is None), f'KS:{index}:{number} event kind changed')
        row = by_offset.get(before.start())
        if row is None:
            continue
        require(row['id'] not in found, 'Duplicate translated event identity')
        found.add(row['id'])
        require(row['translation_wrapped'].replace('\n', '') == row['translation_frozen'], f"Frozen text changed during wrap: {row['id']}")
        require(sha256(row['source_raw'].encode('cp932')) == row['source_sha256'], f"Source ledger hash differs: {row['id']}")
        if row['kind'] == 'message':
            require(before[3] is None, f"Not a source message: {row['id']}")
            start, stop = before.span(2)
            require(source_text[start:stop] == row['source_raw'], f"Source message location differs: {row['id']}")
            a, b = after.span(2)
            actual = decoder.decode(target[target_positions[a]:target_positions[b]])
            expected = '\r\n' + row['translation_wrapped'].replace('\n', '\r\n') + '\r\n'
            require(actual == expected, f"Wrapped message mismatch / outdated build: {row['id']}")
            require(INLINE.findall(row['source_raw']) == INLINE.findall(actual), f"Inline controls changed: {row['id']}")
            undo.append((target_positions[a], target_positions[b], original[source_positions[start]:source_positions[stop]]))
            old_names, new_names = (list(NAME.finditer(before[1])), list(NAME.finditer(after[1])))
            require(len(old_names) == len(new_names), f"Nameplate attributes changed: {row['id']}")
            for old_name, new_name in zip(old_names, new_names):
                require(old_name[1] in names, f'Unknown source nameplate: {old_name[1]}')
                old_a = before.start(1) + old_name.start(1)
                old_b = before.start(1) + old_name.end(1)
                new_a = after.start(1) + new_name.start(1)
                new_b = after.start(1) + new_name.end(1)
                native_name = decoder.decode(target[target_positions[new_a]:target_positions[new_b]])
                require(native_name == names[old_name[1]], f"Nameplate translation differs: {row['id']}")
                undo.append((target_positions[new_a], target_positions[new_b], original[source_positions[old_a]:source_positions[old_b]]))
                name_count += 1
        else:
            require(before[3] is not None, f"Not a source choice: {row['id']}")
            old_word, new_word = (WORD.search(before[3]), WORD.search(after[3]))
            require(old_word is not None and new_word is not None, f"Missing choice word: {row['id']}")
            require(old_word[1] == row['source_raw'], f"Choice source differs: {row['id']}")
            old_a, old_b = (before.start(3) + old_word.start(1), before.start(3) + old_word.end(1))
            new_a, new_b = (after.start(3) + new_word.start(1), after.start(3) + new_word.end(1))
            actual = decoder.decode(target[target_positions[new_a]:target_positions[new_b]])
            require(actual == row['translation_wrapped'], f"Choice translation differs: {row['id']}")
            undo.append((target_positions[new_a], target_positions[new_b], original[source_positions[old_a]:source_positions[old_b]]))
    require(found == {row['id'] for row in expected_rows}, f'KS:{index} ledger/event coverage differs')
    undo_exact_spans(target, undo, original, f'KS:{index}')
    return {'qpi_index': index, 'events': len(source_events), 'translated_records': len(found), 'nameplate_occurrences': name_count, 'source_sha256': sha256(original), 'target_sha256': sha256(target), 'only_visible_spans_changed': True}

def lexical_csv(raw):
    """Return exact byte spans and unescaped host text for every logical cell."""
    text = raw.decode('cp932', errors='strict')
    positions = cp932_offsets(text)
    cells, cursor, row, column = ({}, 0, 0, 0)
    while cursor < len(text):
        first = cursor
        if text[cursor] == '"':
            cursor += 1
            while True:
                require(cursor < len(text), 'Unterminated CSV quoted field')
                if text[cursor] != '"':
                    cursor += 1
                elif cursor + 1 < len(text) and text[cursor + 1] == '"':
                    cursor += 2
                else:
                    cursor += 1
                    break
            require(cursor == len(text) or text[cursor] in ',\r\n', 'Characters after CSV closing quote')
            value = text[first + 1:cursor - 1].replace('""', '"')
        else:
            while cursor < len(text) and text[cursor] not in ',\r\n':
                require(text[cursor] != '"', 'Quote in unquoted CSV field')
                cursor += 1
            value = text[first:cursor]
        cells[row, column] = (positions[first], positions[cursor], value)
        if cursor == len(text):
            break
        if text[cursor] == ',':
            column += 1
            cursor += 1
            if cursor == len(text):
                cells[row, column] = (positions[cursor], positions[cursor], '')
        else:
            cursor += 2 if text[cursor:cursor + 2] == '\r\n' else 1
            row += 1
            column = 0
    return cells

def verify_table(index, original, target, expected_rows, decoder):
    source_cells, target_cells = (lexical_csv(original), lexical_csv(target))
    require(source_cells.keys() == target_cells.keys(), f'CSV:{index} row/column layout changed')
    undo = []
    selected = {(row['source_row'], row['source_column']): row for row in expected_rows}
    require(len(selected) == len(expected_rows), 'Duplicate translated CSV coordinates')
    for coordinate, row in selected.items():
        require(coordinate in source_cells, f"CSV cell missing: {row['id']}")
        a, b, source_value = source_cells[coordinate]
        c, d, _ = target_cells[coordinate]
        require(source_value == row['source'], f"CSV source differs: {row['id']}")
        encoded_cell = decoder.decode(target[c:d])
        actual = next(csv.reader(io.StringIO(encoded_cell, newline='')))[0]
        require(actual == row['translation'], f"CSV translation differs: {row['id']}")
        undo.append((c, d, original[a:b]))
    undo_exact_spans(target, undo, original, f'CSV:{index}')
    return {'qpi_index': index, 'translated_cells': len(selected), 'source_sha256': sha256(original), 'target_sha256': sha256(target), 'only_selected_lexical_cells_changed': True}

def verify(payload_path):
    source = Payload(ROOT / 'source')
    payload = Payload(payload_path)
    mapping = load('analysis/transport-map.json')['mapping']
    require(len(set(mapping.values())) == len(mapping), 'Transport aliases are not unique')
    decoder = NativeInputDecoder({alias: real for real, alias in mapping.items()})
    wrapped = load('analysis/translations-wrapped.json')
    require(len(wrapped) == 53812 and len({r['id'] for r in wrapped}) == 53812, 'Final translation ledger coverage differs')
    ks_rows = defaultdict(list)
    for row in wrapped:
        ks_rows[row['qpi_index']].append(row)
    csv_rows = defaultdict(list)
    table_rows = load('table_ui_translations.json')
    require(len(table_rows) == 256, 'Final UI table coverage differs')
    for row in table_rows:
        csv_rows[row['qpi_index']].append(row)
    names = load('display_name_translations.json')
    intended = {'KS': set(ks_rows) | {1}, 'CSV': set(csv_rows), 'GOF': set(range(2, 20))}
    containers, ks_reports, csv_reports = ({}, [], [])
    native_ks, source_ks = ({}, {})
    source_akb = patched_akb = None
    for pack in ('KS', 'CSV', 'GOF'):
        old_index, old_data = (source.read(f'DATA/{pack}.QPI'), source.read(f'DATA/{pack}.QPK'))
        new_index, new_data = (payload.read(f'DATA/{pack}.QPI'), payload.read(f'DATA/{pack}.QPK'))
        require(old_index[:20] == new_index[:20] and old_data[:20] == new_data[:20], f'{pack} native revision/header changed')
        old_records, new_records = (read_container(old_index, old_data), read_container(new_index, new_data))
        require(len(old_records) == len(new_records), f'{pack} member count changed')
        actual_changes, unchanged_stored = ([], 0)
        for old, new in zip(old_records, new_records):
            number = old['index']
            require(old['live'] == new['live'], f'{pack}:{number} live/sentinel identity changed')
            if not old['live']:
                require(old['flags'] == new['flags'], f'{pack}:{number} sentinel flags changed')
                continue
            require(old['flags'] >> 30 == new['flags'] >> 30, f'{pack}:{number} storage mode changed')
            if number not in intended[pack]:
                require(old['stored'] == new['stored'], f'{pack}:{number} non-target compressed/stored bytes changed')
                unchanged_stored += 1
            if old['raw'] != new['raw']:
                require(number in intended[pack], f'{pack}:{number} unexpected changed member')
                actual_changes.append(number)
            if pack == 'KS':
                if number == 1:
                    source_akb, patched_akb = (old['raw'], new['raw'])
                else:
                    source_ks[number], native_ks[number] = (old['raw'], new['raw'])
                    if number in ks_rows:
                        ks_reports.append(verify_script(number, old['raw'], new['raw'], ks_rows[number], names, decoder))
            elif pack == 'CSV' and number in csv_rows:
                csv_reports.append(verify_table(number, old['raw'], new['raw'], csv_rows[number], decoder))
        containers[pack] = {'live_members': sum((r['live'] for r in new_records)), 'changed_member_indices': actual_changes, 'non_target_stored_bytes_identical_members': unchanged_stored, 'qpi_sha256': sha256(new_index), 'qpk_sha256': sha256(new_data)}
    require(len(ks_reports) == len(ks_rows), 'Container/ledger script coverage differs')
    require(sum((r['translated_records'] for r in ks_reports)) == 53812, 'Packaged message/choice coverage differs')
    require(sum((r['translated_cells'] for r in csv_reports)) == 256, 'Packaged UI coverage differs')
    from mahou_akb import verify_akb
    akb_result = verify_akb(source_akb, patched_akb, native_ks, original_scripts=source_ks, named_index=load('analysis/named-resource-index.json'))
    return {'valid': True, 'title_id': 'PCSG00580', 'runtime_tested': False, 'input': str(Path(payload_path)), 'translation_ledger_sha256': sha256((ROOT / 'analysis/translations-wrapped.json').read_bytes()), 'transport_map_sha256': sha256((ROOT / 'analysis/transport-map.json').read_bytes()), 'containers': containers, 'records_verified': 53812, 'ui_cells_verified': 256, 'nameplate_occurrences_verified': sum((r['nameplate_occurrences'] for r in ks_reports)), 'all_non_visible_ks_bytes_identical_after_inverse_visible_spans': True, 'all_non_target_csv_lexical_bytes_identical_after_inverse_cells': True, 'ks_scripts': ks_reports, 'csv_tables': csv_reports, 'akb': akb_result, 'separate_checks_required': ['verify_full_fonts.py', 'verify_native_eboot.py', 'release ZIP manifest/path whitelist'], 'independence': 'Native containers, CP932 input lookup, event/span readback and CSV lexical spans implemented here; no qpk_codec/build_translated_resources reuse. AKB uses its dedicated independent verifier.'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--payload', type=Path, default=ROOT / 'build')
    parser.add_argument('--report', type=Path, default=ROOT / 'analysis/final-resource-independent-verification.json')
    args = parser.parse_args()
    try:
        report = verify(args.payload)
    except Exception as error:
        report = {'valid': False, 'runtime_tested': False, 'input': str(args.payload), 'error_type': type(error).__name__, 'error': str(error)}
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report, ensure_ascii=False))
        raise
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('valid', 'records_verified', 'ui_cells_verified', 'nameplate_occurrences_verified')}, ensure_ascii=False))
if __name__ == '__main__':
    main()
