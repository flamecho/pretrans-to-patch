import argparse
import json
import re
import struct
from pathlib import Path


def segments(raw):
    cursor = 0
    while cursor < len(raw):
        end = raw.find(b'\x1b', cursor)
        if end < 0:
            end = len(raw)
        if end > cursor:
            text = raw[cursor:end].decode('cp932')
            if '\0' in text:
                raise ValueError('unexpected NUL outside ESC')
            yield text
        if end == len(raw):
            break
        if end + 3 > len(raw) or end + 3 + raw[end + 2] > len(raw):
            raise ValueError('truncated ESC')
        cursor = end + 3 + raw[end + 2]
        yield dict(at=end, opcode=raw[end + 1], payload=raw[end + 3:cursor].hex())


def calls(code, event):
    name = event.encode('cp932') + b'\0'
    prefix = b'\x04' + struct.pack('<H', len(name)) + name
    pattern = rb'\x02(.{4})' + re.escape(prefix) + rb'\x02(.{4})\x02(.{4})\x1e\xf9\x07\x87\x4c'
    result = {}
    for match in re.finditer(pattern, code, re.S):
        key, slot, argc = (int.from_bytes(field, 'little') for field in match.groups())
        result.setdefault(slot, []).append(dict(offset=match.start(), key=key, argc=argc))
    return result


def parse(blob, refs=None):
    number, = struct.unpack_from('<I', blob)
    start = 4 + 4 * number
    if start > len(blob):
        raise ValueError('truncated slot table')
    slots = struct.unpack_from(f'<{number}i', blob, 4)
    count = max(slots, default=-1) + 1
    base = start + 8 * count
    if base > len(blob) or any(value < -1 for value in slots):
        raise ValueError('invalid physical table')
    if refs and any(slot >= number or slots[slot] < 0 for slot in refs):
        raise ValueError('call references missing slot')
    for slot, physical in enumerate(slots):
        if physical == -1:
            continue
        offset, size = struct.unpack_from('<II', blob, start + 8 * physical)
        offset += base
        raw = blob[offset:offset + size]
        if len(raw) != size or not raw.endswith(b'\0'):
            raise ValueError(f'invalid span for slot {slot}')
        yield dict(slot=slot, physical=physical, offset=offset, size=size,
                   parts=list(segments(raw[:-1])), calls=(refs or {}).get(slot, []))


def self_test():
    raw = b'A\x1b\xbf\x04\0\0\0\0B\0'
    blob = struct.pack('<IiiiII', 3, -1, 0, 0, 0, len(raw)) + raw
    code = bytes.fromhex('02 01000000 04 0200 5800 02 01000000 02 01000000 1ef907874c')
    records = list(parse(blob, calls(code * 2, 'X')))
    assert [row['slot'] for row in records] == [1, 2]
    assert records[0]['parts'][1]['payload'] == '00000000'
    assert [ref['offset'] for ref in records[0]['calls']] == [0, len(code)]
    for invalid in (blob[:-1], blob[:-2] + b'\x1b\0'):
        try:
            list(parse(invalid))
        except ValueError:
            continue
        raise AssertionError('malformed input accepted')
    print('OK')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Read sparse CP932 ETB and optional same-event EBC references as JSONL')
    parser.add_argument('etb', nargs='?', type=Path)
    parser.add_argument('--ebc', type=Path)
    parser.add_argument('--event', help='Exact event stem without directory or extension')
    parser.add_argument('--describe', action='store_true')
    parser.add_argument('--self-test', action='store_true')
    options = parser.parse_args()
    if options.describe:
        print('Python 3.9+ stdlib | python -B koei_etb.py TABLE.etb [--ebc SCRIPT.ebc --event EVENT] | offsets in bytes relative to each file, zero-based slots, raw ESC payloads in hex')
    elif options.self_test:
        self_test()
    elif not options.etb or bool(options.ebc) != bool(options.event):
        parser.error('supply ETB and optionally both --ebc and --event')
    else:
        references = calls(options.ebc.read_bytes(), options.event) if options.ebc else {}
        for record in parse(options.etb.read_bytes(), references):
            print(json.dumps(record, ensure_ascii=False))
