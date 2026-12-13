"""Compile exact SCR2 deltas and the original archive structure."""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import sys
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'adapters'), _ptp_config.value('input_4439783924')]
from audit_sorayume import sora, archive

def sha(data):
    return hashlib.sha256(data).hexdigest()

def operands(code, offset, size):
    cursor = offset + 5
    end = offset + size
    out = []
    while cursor < end:
        kind = code[cursor]
        cursor += 1
        if kind == 3:
            stop = code.index(0, cursor, end)
            value = code[cursor:stop]
            cursor = stop + 1
        else:
            width = sora.D.SIZES[kind]
            value = code[cursor:cursor + width]
            cursor += width
        out.append((kind, value))
    assert cursor == end
    return out

def pack_archive(entries, blobs):
    index = bytearray(b'LSDARC V.100' + struct.pack('<I', len(entries)))
    payload = bytearray()
    for entry in entries:
        blob = blobs[entry['name']]
        padded = len(blob) + 2047 & ~2047
        index.extend(struct.pack('<IIII', 0, len(payload), len(blob), padded))
        index.extend(entry['name'].encode('cp932') + b'\x00')
        payload.extend(blob)
        payload.extend(b'\x00' * (padded - len(blob)))
    return (bytes(index), bytes(payload))

def decode(raw, extension):
    table = {bytes.fromhex(r['code']): r['char'] for r in extension}
    text = []
    position = 0
    while position < len(raw):
        n = 2 if 129 <= raw[position] <= 159 or 224 <= raw[position] <= 234 else 1
        value = bytes(raw[position:position + n])
        text.append(table[value] if value in table else value.decode('cp932'))
        position += n
    return ''.join(text)

def main():
    records = [json.loads(line) for line in (WORK / 'layout_ready/records.jsonl').open(encoding='utf-8')]
    font = json.loads((WORK / 'fonts_ready/proof.json').read_text('utf-8'))
    codes = {c: bytes.fromhex(value) for c, value in font['character_encoding'].items()}
    extra_codes = {c: bytes.fromhex(value) for c, value in font['extra_ascii_encoding'].items()}
    extension = font['extension']

    def encode(text, extra=False):
        result = bytearray()
        for char in text:
            if extra and char in extra_codes:
                result.extend(extra_codes[char])
            else:
                result.extend(codes[char] if char in codes else char.encode('cp932'))
        assert decode(result, extension) == text
        return bytes(result)
    edits = defaultdict(dict)
    for row in records:
        if row['op'] == -1:
            continue
        key = (row['offset'], row['operand'])
        if key in edits[row['script']]:
            assert edits[row['script']][key] == row['text'], row
        edits[row['script']][key] = row['text']
    entries, data = archive.load(WORK / 'resources/SCRDATA.BIN', WORK / 'resources/SCRDATA.ARC')
    outputs = {}
    stats = Counter()
    max_instruction = 0
    for entry in entries:
        name = entry['name']
        original = archive.unpack_entry(data, entry)
        rows, error = sora.D.disasm(original)
        assert not error
        result = bytearray(original[:16])
        pending = dict(edits[name])
        for offset, op, size, ident, _ in rows:
            body = bytearray()
            for oi, (kind, value) in enumerate(operands(original, offset, size)):
                target = pending.pop((offset, oi), None)
                if target is not None:
                    assert kind == 3
                    replacement = encode(target)
                    stats['planned_script_text_fields'] += 1
                    stats['changed_script_text_fields'] += value != replacement
                    value = replacement
                body.append(kind)
                body.extend(value)
                if kind == 3:
                    body.append(0)
            length = len(body) + 5
            assert 5 <= length <= 255, (name, ident, length)
            max_instruction = max(max_instruction, length)
            result.extend(struct.pack('<HBH', op, length, ident))
            result.extend(body)
        assert not pending
        end = rows[-1][0] + rows[-1][2] if rows else 16
        assert original[end:] == b'\x00'
        result.extend(original[end:])
        parsed, error = sora.D.disasm(result)
        assert not error and len(parsed) == len(rows)
        assert [(r[1], r[3]) for r in parsed] == [(r[1], r[3]) for r in rows]
        stats['instructions'] += len(rows)
        stats['scripts'] += 1
        stats['changed_scripts'] += result != original
        outputs[name] = bytes(result)
    destination = WORK / 'payload_ready'
    destination.mkdir(exist_ok=True)
    index, payload = pack_archive(entries, outputs)
    for name, blob in [('SCRDATA.BIN', index), ('SCRDATA.ARC', payload)]:
        path = destination / name
        assert not path.exists()
        path.write_bytes(blob)
    fonts_entries, fonts_data = archive.load(WORK / 'resources/FONTDATA.BIN', WORK / 'resources/FONTDATA.ARC')
    fonts = {entry['name']: archive.unpack_entry(fonts_data, entry) for entry in fonts_entries}
    assert set(fonts) == {'FONTMARU', 'FONTMIN', 'UNICODE_SJIS'}
    for name in fonts:
        fonts[name] = (WORK / 'fonts_ready' / name).read_bytes()
    index, payload = pack_archive(fonts_entries, fonts)
    (destination / 'FONTDATA.BIN').write_bytes(index)
    (destination / 'FONTDATA.ARC').write_bytes(payload)
    extras = {}
    for path in sorted((WORK / 'layout_ready/omake').glob('*.dat')):
        text = path.read_bytes().decode('utf-8')
        blob = encode(text, extra=True)
        output = destination / 'omake' / path.name
        output.parent.mkdir(exist_ok=True)
        output.write_bytes(blob)
        source = (WORK / 'resources/omake' / path.name).read_bytes()
        actual = decode(blob, extension)
        assert actual == text
        assert actual.count('#') == source.count(b'#')
        stats['extra_hash_page_markers'] += actual.count('#')
        extra_rows = [r for r in records if r['script'] == 'omake/' + path.name]
        stats['extra_paragraphs'] += len(extra_rows)
        extras[path.name] = {'source_sha256': sha(source), 'output_sha256': sha(blob), 'paragraphs': len(extra_rows), 'page_markers': actual.count('#')}
    for stem, expected in [('SCRDATA', outputs), ('FONTDATA', fonts)]:
        actual_entries, actual_data = archive.load(destination / (stem + '.BIN'), destination / (stem + '.ARC'))
        assert [e['name'] for e in actual_entries] == list(expected)
        for entry in actual_entries:
            assert archive.unpack_entry(actual_data, entry) == expected[entry['name']]
    assert stats['instructions'] == 224374 and stats['scripts'] == 407
    assert stats['extra_paragraphs'] == 1768 and stats['extra_hash_page_markers'] == 49
    report = {'status': 'PASS', 'counts': dict(stats), 'max_instruction_bytes': max_instruction, 'extras': extras, 'runtime_tested': False}
    (destination / 'proof.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
if __name__ == '__main__':
    main()
