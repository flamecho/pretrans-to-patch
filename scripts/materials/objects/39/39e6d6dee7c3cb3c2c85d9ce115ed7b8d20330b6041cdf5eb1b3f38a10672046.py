"""Record typed LucaSystem control-flow fields in the validated Switch script PAK."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import struct
import re
from audit_yamiiro import pak, instructions, u16, u32

def lzw_words(blob, size):
    table = [bytes([i]) for i in range(256)] + [b'']
    out = bytearray()
    last = None
    for code, in struct.iter_unpack('<H', blob):
        if len(out) >= size:
            break
        value = table[code] if code < len(table) else last + last[:1]
        assert value and code <= len(table)
        out.extend(value)
        if last:
            table.append(last + value[:1])
        last = value
    assert len(out) == size, (len(out), size)
    return bytes(out)

def decode_labels(data):
    assert data[:4] == b'LZW\x00' and u32(data, 8) == 1
    codes, size = struct.unpack_from('<II', data, 12)
    assert size == u32(data, 4) and len(data) == 20 + 2 * codes
    return lzw_words(data[20:], size)

def verify_labels(data, script_names, starts):
    lines = data.decode('utf-8').split('\r\n')
    assert lines[-1] == ''
    lines.pop()
    assert len(lines) == len(script_names) + 1 and lines[0] == ''
    lines = lines[1:]
    rx = re.compile('([^:(),]+):(\\d+)\\((\\d+)\\),')
    labels = []
    for name, line in zip(script_names, lines):
        if not line:
            continue
        here = 0
        positions = sorted(starts[name])
        for m in rx.finditer(line):
            assert m.start() == here, (name, line, here)
            addr, ordinal = (int(m[2]), int(m[3]))
            assert addr in starts[name]
            assert ordinal >= 1
            labels.append({'member': name, 'label': m[1], 'offset': addr, 'source_line': ordinal, 'instruction_index': positions.index(addr)})
            here = m.end()
        assert here == len(line), (name, line)
    return labels

def fields(source):
    directory = pak(source)
    data = {name: source[pos:pos + n] for name, (pos, n) in zip(directory['names'], directory['entries'])}
    names = [n for n in data if not n.startswith('_') or n.startswith('_varset')]
    starts = {name: {o for o, _, _, _ in instructions(data[name])} for name in names}
    refs = []
    counts = Counter()
    cross = []
    for name in names:
        raw = data[name]
        for start, n, op, f in instructions(raw):
            end = start + n
            param = start + 4 + 2 * min(f, 2)
            if op == 15:
                assert end - param == 4
                offsets = [param]
            elif op in (18, 19):
                expr_len, = struct.unpack_from('<h', raw, param)
                assert expr_len < 0
                assert raw[end - 5] == 0 and param + 3 - expr_len == end - 4
                offsets = [end - 4]
            elif op == 16:
                expr_len, = struct.unpack_from('<h', raw, param)
                assert expr_len < 0
                anchor = param + 3 - expr_len
                assert raw[anchor - 1] == 0 and (end - anchor) % 6 == 0
                offsets = list(range(anchor + 2, end - 3, 6))
            elif op == 21:
                nchar, = struct.unpack_from('<h', raw, param)
                assert nchar < 0
                anchor = param + 3 - nchar
                assert raw[anchor - 1] == 0
                target = raw[param + 2:anchor - 1].decode('utf-8')
                assert target in data
                if anchor != end:
                    assert anchor + 4 == end
                    offset = u32(raw, anchor)
                    assert offset in starts[target]
                    refs.append([name, anchor, target, offset])
                    counts['external_15'] += 1
                else:
                    cross.append([name, start, target])
                    counts['scene_start_15'] += 1
                continue
            else:
                continue
            for field in offsets:
                destination = u32(raw, field)
                assert destination in starts[name] or destination == len(raw), (name, hex(start), hex(op), hex(destination))
                refs.append([name, field, name, destination])
                counts['local_%02x' % op] += 1
    for pos, n, op, f in instructions(data['_arflag']):
        assert (op, f, n) == (31, 1, 16)
        file_id = u16(data['_arflag'], pos + 6)
        target = directory['names'][file_id - directory['first_id']]
        assert target in starts and u16(data['_arflag'], pos + 10) < 128
        counts['archive_flag_records_preserved'] += 1
    decoded = decode_labels(data['_scr_label'])
    labels = verify_labels(decoded, names, starts)
    return (refs, counts, cross, decoded, labels)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    source = (a.work / 'resources/SCRIPT.PAK').read_bytes()
    refs, counts, cross, labels, label_rows = fields(source)
    (a.work / 'script_label_decoded.bin').write_bytes(labels)
    result = {'relocatable_fields': refs, 'counts': dict(counts), 'scene_start_calls': cross, 'decoded_debug_label_bytes': len(labels), 'debug_labels': label_rows, 'runtime_tested': False}
    (a.work / 'script_addresses.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Typed jumps', dict(counts), 'validated label rows', len(label_rows), 'label bytes', len(labels), flush=True)
if __name__ == '__main__':
    main()
