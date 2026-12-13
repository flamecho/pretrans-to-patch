# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Orange ADV text and choices from the Switch RomFS."""
import argparse
from bisect import bisect_right
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
TEXT_OPS = {16, 17}
MAX_TEXT_BYTES = 96
MAX_SELECT_BYTES = 96

def load_moji(path, expected_entries=1708):
    raw = path.read_bytes()
    if len(raw) % 2:
        raise ValueError('moji.tbl has an odd byte length')
    table = [chr(int.from_bytes(raw[index:index + 2], 'little')) for index in range(0, len(raw), 2)]
    if expected_entries is not None and len(table) != expected_entries:
        raise ValueError(f'unexpected moji.tbl entry count: {len(table)} (expected {expected_entries})')
    return table

def decode_text(raw, table):
    result = []
    index = 0
    while index < len(raw):
        value = raw[index]
        if value == 0:
            break
        if 192 <= value <= 198:
            if index + 1 >= len(raw):
                raise ValueError('truncated custom character')
            char_index = (value & 15) << 8 | raw[index + 1]
            if char_index >= len(table):
                raise ValueError(f'custom character index out of range: {char_index:#x}')
            result.append(table[char_index])
            index += 2
            continue
        if value == 9:
            result.append(' ')
            index += 1
            continue
        if value == 16:
            index += 2 if index + 1 < len(raw) else 1
            continue
        if value == 92 and index + 1 < len(raw):
            escaped = raw[index + 1]
            if escaped in (34, 92):
                result.append(chr(escaped))
            index += 2
            continue
        if value == 37 and index + 1 < len(raw):
            if raw[index + 1] == ord('C'):
                index += 2
                while index < len(raw) and 48 <= raw[index] <= 57:
                    index += 1
                continue
            result.append('%')
            result.append(chr(raw[index + 1]))
            index += 2
            continue
        if value in (10, 13):
            index += 1
            continue
        if value >= 32:
            result.append(chr(value))
        index += 1
    return ''.join(result).strip(' \t')

def japanese_count(text):
    return sum(('\u3000' <= char <= '鿿' or '\u3040' <= char <= 'ヿ' for char in text))

def accepted_text(text, include_ascii=False, table=()):
    if not text.strip():
        return False
    if japanese_count(text) >= 2:
        return True
    if not include_ascii:
        return False
    if any(('\u3000' <= char <= '鿿' or '\u3040' <= char <= 'ヿ' for char in text)):
        return False
    if any((ord(char) < 32 or 127 <= ord(char) <= 159 for char in text)):
        return False
    if any((ord(char) >= 128 and char not in table for char in text)):
        return False
    return sum((char.isascii() and char.isalpha() for char in text)) >= 2

def in_spans(position, spans):
    return span_end(position, spans) is not None

def span_end(position, spans):
    index = bisect_right(spans, (position, 1 << 63)) - 1
    if index >= 0:
        start, end = spans[index]
        if start <= position < end:
            return end
    return None

def normalize_spans(spans):
    merged = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged

def read_extended_records(path, data, table, include_ascii=False):
    records = []
    spans = []
    position = 64
    while position + 6 <= len(data):
        if position and data[position - 1] in range(192, 199):
            position += 1
            continue
        if data[position] == 16 and data[position + 1:position + 5] == b'\x00\x00\x01\x00':
            length_offset, body_offset, kind = (position + 5, position + 6, 'text')
        elif data[position] == 112 and data[position + 2:position + 6] == b'\x00\x00\x01\x00':
            length_offset, body_offset, kind = (position + 6, position + 7, 'choice')
        else:
            position += 1
            continue
        length = data[length_offset]
        end = body_offset + length
        if not length or length > MAX_TEXT_BYTES or end > len(data):
            position += 1
            continue
        try:
            text = decode_text(data[body_offset:end], table)
        except ValueError:
            position += 1
            continue
        if not accepted_text(text, include_ascii, table):
            position += 1
            continue
        records.append({'source': path.name, 'offset': position, 'kind': kind, 'text': text})
        spans.append((position, end))
        position = end
    return (records, spans)

def read_text_records(path, data, table, excluded_spans=(), include_ascii=False):
    records = []
    spans = []
    rejected = []
    excluded_spans = normalize_spans(excluded_spans)
    position = 64
    while position + 2 <= len(data):
        occupied = span_end(position, excluded_spans)
        if occupied is not None:
            position = occupied
            continue
        if position > 0 and data[position - 1] in range(192, 199) and (position < 2 or data[position - 2] not in range(192, 199)):
            position += 1
            continue
        opcode = data[position]
        if opcode not in TEXT_OPS:
            position += 1
            continue
        length = data[position + 1]
        if include_ascii and opcode == 17 and (length > MAX_TEXT_BYTES):
            position += 1
            continue
        end = position + 2 + length
        if not length or length > MAX_TEXT_BYTES or end > len(data):
            if length > MAX_TEXT_BYTES:
                rejected.append({'source': path.name, 'offset': position, 'opcode': opcode, 'length': length, 'reason': 'display candidate exceeds the verified string-size band'})
            position += 1
            continue
        raw = data[position + 2:end]
        try:
            text = decode_text(raw, table)
        except ValueError as error:
            rejected.append({'source': path.name, 'offset': position, 'opcode': opcode, 'length': length, 'reason': str(error)})
            position += 1
            continue
        if include_ascii and opcode == 17 and (japanese_count(text) < 2):
            position += 1
            continue
        if not accepted_text(text, include_ascii, table):
            position += 1
            continue
        records.append({'source': path.name, 'offset': position, 'kind': 'text2' if opcode == 17 else 'text', 'text': text})
        spans.append((position, end))
        position = end
    return (records, spans, rejected)

def merge_adjacent_text_records(records, spans):
    merged_records = []
    merged_spans = []
    for record, span in zip(records, spans):
        if merged_records and record['kind'] == 'text' and (merged_records[-1]['kind'] == 'text') and (merged_spans[-1][1] == span[0]):
            previous = merged_records[-1]
            previous['text'] += record['text']
            if 'source_spans' not in previous:
                previous['source_spans'] = [list(merged_spans[-1])]
            previous['source_spans'].append(list(span))
            merged_spans[-1] = (merged_spans[-1][0], span[1])
        else:
            merged_records.append(dict(record))
            merged_spans.append(span)
    return (merged_records, merged_spans)

def read_free_selects(path, data, table, excluded_spans=(), rejected=None, include_ascii=False):
    records = []
    spans = []
    excluded_spans = normalize_spans(excluded_spans)
    position = 64
    while position + 5 <= len(data):
        occupied = span_end(position, excluded_spans)
        if occupied is not None:
            position = occupied
            continue
        if data[position] != 124 or (position and data[position - 1] in range(192, 199)):
            position += 1
            continue
        length = data[position + 4]
        end = position + 5 + length
        if not length or length > MAX_SELECT_BYTES or end > len(data):
            position += 1
            continue
        try:
            text = decode_text(data[position + 5:end], table)
        except ValueError as error:
            if rejected is not None:
                rejected.append({'source': path.name, 'offset': position, 'opcode': data[position], 'length': length, 'reason': str(error)})
            position += 1
            continue
        if accepted_text(text, include_ascii, table):
            records.append({'source': path.name, 'offset': position, 'kind': 'choice', 'text': text})
            spans.append((position, end))
            position = end
        else:
            position += 1
    return (records, spans)

def read_branch_choices(path, data, excluded_spans, table, include_ascii=False):
    records = []
    spans = []
    seen = set()
    excluded_spans = normalize_spans(excluded_spans)
    for position in range(64, len(data) - 10):
        if in_spans(position, excluded_spans):
            continue
        if data[position:position + 2] == b'\x86}':
            target_offsets = (position + 2, position + 6)
        elif data[position:position + 3] == b'\x85\xa7}':
            target_offsets = (position + 3, position + 7)
        else:
            continue
        if position and data[position - 1] in range(192, 199):
            continue
        targets = tuple((int.from_bytes(data[offset:offset + 4], 'little') for offset in target_offsets))
        for target in targets:
            if target < 64 or target > len(data):
                continue
            candidates = []
            for length in range(1, min(MAX_TEXT_BYTES, target - 64) + 1):
                field = target - length - 1
                if field < 65 or data[field] != length or data[field - 1] not in (0, 1):
                    continue
                start = field - 2 if data[field - 2:field] == b'\xfc\x00' else field
                if any((start < occupied_end and target > occupied_start for occupied_start, occupied_end in excluded_spans)):
                    continue
                try:
                    text = decode_text(data[field + 1:target], table)
                except ValueError:
                    continue
                if not accepted_text(text, include_ascii, table) or any((ord(char) < 32 or 127 <= ord(char) <= 159 for char in text)):
                    continue
                if any((marker in text for marker in '#@%')):
                    continue
                candidates.append((length, start, field, text))
            if not candidates:
                continue
            _, start, field, text = min(candidates)
            key = (start, target, text)
            if key in seen:
                continue
            seen.add(key)
            records.append({'source': path.name, 'offset': start, 'kind': 'choice', 'text': text})
            spans.append((start, target))
    return (records, spans)

def read_chart_titles(table_dir):
    records = []
    for path in sorted(table_dir.glob('diagram_info_ch*.json')):
        rows = json.loads(path.read_text(encoding='utf-8'))['data']
        for index, row in enumerate(rows):
            text = row.get('Name', '')
            if row.get('Type') == 1 and text:
                records.append({'source': path.name, 'offset': index, 'kind': 'chart', 'text': text})
    return records

def write_output(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join((record['text'] for record in records)) + '\n')

def overlaps(left, right):
    return left[0] < right[1] and right[0] < left[1]

def extract(romfs, output, audit_dir=None, expected_moji_entries=1708, merge_adjacent_text=False, include_ascii=False, expected_script_count=35):
    data_dir = romfs / 'Data' if (romfs / 'Data').is_dir() else romfs
    adv_dir = data_dir / 'StreamingAssets' / 'Adv'
    bin_dir = adv_dir / 'Bin'
    table_dir = adv_dir / 'Tbl'
    moji_path = bin_dir / 'moji.tbl'
    if not moji_path.is_file():
        raise FileNotFoundError(f'missing {moji_path}')
    table = load_moji(moji_path, expected_moji_entries)
    scripts = sorted((path for path in bin_dir.glob('*.bin') if re.fullmatch('\\d{2}-\\d{2}\\.bin', path.name)))
    if len(scripts) != expected_script_count:
        raise ValueError(f'expected {expected_script_count} chapter scripts, found {len(scripts)}')
    records = []
    rejected = []
    per_script = {}
    for path in scripts:
        data = path.read_bytes()
        extended_records, extended_spans = read_extended_records(path, data, table, include_ascii)
        choice_records, choice_spans = read_free_selects(path, data, table, extended_spans, rejected, include_ascii)
        text_records, text_spans, rejected_records = read_text_records(path, data, table, extended_spans + choice_spans, include_ascii)
        branch_records, branch_spans = read_branch_choices(path, data, extended_spans + choice_spans, table, include_ascii)
        kept_text = []
        kept_text_spans = []
        for row, span in zip(text_records, text_spans):
            if any((overlaps(span, branch_span) and branch_span[0] <= span[0] and (span[1] <= branch_span[1]) for branch_span in branch_spans)):
                continue
            kept_text.append(row)
            kept_text_spans.append(span)
        if merge_adjacent_text:
            kept_text, kept_text_spans = merge_adjacent_text_records(kept_text, kept_text_spans)
        kept_branches = []
        for row, span in zip(branch_records, branch_spans):
            if any((overlaps(span, text_span) and text_span[0] <= span[0] and (span[1] <= text_span[1]) for text_span in kept_text_spans)):
                continue
            kept_branches.append(row)
        script_records = sorted(kept_text + extended_records + choice_records + kept_branches, key=lambda row: (row['offset'], row['kind']))
        for row in script_records:
            row['line'] = len(records) + 1
            records.append(row)
        rejected.extend(rejected_records)
        per_script[path.name] = {'bytes': path.stat().st_size, 'text': sum((row['kind'] in ('text', 'text2') for row in kept_text + extended_records)), 'choices': len(choice_records) + len(kept_branches) + sum((row['kind'] == 'choice' for row in extended_records)), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    charts = read_chart_titles(table_dir)
    for row in charts:
        row['line'] = len(records) + 1
        records.append(row)
    write_output(output, records)
    counts = Counter((row['kind'] for row in records))
    summary = {'source': str(romfs), 'scripts': len(scripts), 'expected_scripts': expected_script_count, 'moji_entries': len(table), 'include_ascii': include_ascii, 'text_rows': counts['text'] + counts['text2'], 'text': counts['text'], 'text2': counts['text2'], 'choices': counts['choice'], 'chart_titles': counts['chart'], 'rows': len(records), 'rejected_long_or_invalid_candidates': len(rejected), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'per_script': per_script}
    if audit_dir:
        audit_dir.mkdir(parents=True, exist_ok=True)
        with (audit_dir / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
            for row in records:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        with (audit_dir / 'rejected.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
            for row in rejected:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        (audit_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('romfs', type=Path, help='decrypted RomFS directory or its Data subdirectory')
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit-dir', type=Path)
    parser.add_argument('--moji-entries', type=int, default=1708, help='expected moji.tbl entry count (default: 1708)')
    parser.add_argument('--merge-adjacent-text', action='store_true', help='merge adjacent 0x10 text records for verified builds')
    parser.add_argument('--include-ascii', action='store_true', help='also accept ASCII text records with at least two Latin letters')
    parser.add_argument('--expected-scripts', type=int, default=35, help='expected number of chapter scripts (default: 35)')
    args = parser.parse_args()
    print(json.dumps(extract(args.romfs, args.output, args.audit_dir, args.moji_entries, args.merge_adjacent_text, args.include_ascii, args.expected_scripts), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
