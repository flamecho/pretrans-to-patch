"""Resize the verified Switch STCM2L message objects and relocate typed references."""
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import struct
NAME = '#Name[1]'
NAME_ZH = '菲奥娜'
NAME_EXCEPTIONS = {('SCRIPT/122.DAT', 623), ('SCRIPT/122.DAT', 943), ('SCRIPT_fd/123.DAT', 405)}
SHAPE = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')

def u(data, pos):
    return struct.unpack_from('<I', data, pos)[0]

def i(data, pos, n):
    return struct.unpack_from(f'<{n}I', data, pos)

def layout(data):
    assert data.startswith(b'STCM2L')
    export, count, _, link, zero1, zero2, zero3, debug = i(data, 32, 8)
    assert not (zero1 or zero2 or zero3)
    assert data[export - 12:export] == b'EXPORT_DATA\x00'
    assert link == export + count * 40 + 16 and data[link - 16:link] == b'COLLECTION_LINK\x00'
    assert debug == link + 200
    assert all((u(data, k) == 0 for k in range(link, link + 64, 4) if k != link + 4))
    assert u(data, link + 4) == link + 64
    assert data[link + 64:link + 72] == b'ID_TEXT\x00'
    pos = data.index(b'CODE_START_') + 16
    start = pos
    commands = {}
    refs = [32, 44, 60, link + 4]
    entries = set()
    while pos < export - 8:
        op, n, size = i(data, pos, 3)
        assert 12 + n * 12 <= size and (not size % 4) and (pos + size <= export - 8)
        commands[pos] = (op, n, size)
        if (op, n, size) == (0, 0, 16):
            entries.add(pos + 12)
        if 4096 <= op < 1073741824:
            refs.append(pos)
        for arg in range(pos + 12, pos + 12 + 12 * n, 12):
            for j, val in enumerate(i(data, arg, 3)):
                if 0 < val < 1073741824:
                    assert val < export - 8 and val % 4 == 0, (pos, arg, j, val)
                    refs.append(arg + 4 * j)
        pos += size
    assert pos == export - 8 and data[pos:export] == b'RT_DATA\x00'
    for p, (op, n, size) in commands.items():
        if 4096 <= op < 1073741824:
            assert op in entries or op in commands, (p, op)
    for p in range(export, export + count * 40, 40):
        assert u(data, p) == 0 and (u(data, p + 36) in entries or u(data, p + 36) in commands)
        refs.append(p + 36)
    strings = u(data, debug)
    assert debug < strings < len(data) and (strings - debug) % 4 == 0
    for p in range(debug, strings, 4):
        assert strings <= u(data, p) < len(data)
        refs.append(p)
    return (start, commands, refs)

def translated_text(row, adjustments):
    original = ''.join((r[3] for r in row['records']))
    text = row['translation']
    raw_names = original.count(NAME)
    assert text is not None and (not any((c in text for c in '\r\n\x00')))
    assert all((mark == NAME for mark in SHAPE.findall(original))), (row['file'], original)
    assert not SHAPE.search(text)
    if raw_names:
        used = text.count(NAME_ZH)
        loc = (row['file'], row['records'][0][2])
        if used != raw_names:
            assert loc in NAME_EXCEPTIONS and 0 < used < raw_names, loc
            adjustments.append({'file': loc[0], 'id': loc[1], 'source_slots': raw_names, 'translation_slots': used})
        text = text.replace(NAME_ZH, NAME)
        assert text.replace(NAME, NAME_ZH) == row['translation']
    return text

def split_text(row, text):
    tokens = re.findall('#Name\\[1\\]|[\\s\\S]', text)
    weights = lambda parts: sum((3 if t == NAME else int(ord(t) > 127) + 1 for t in parts))
    src = [weights(re.findall('#Name\\[1\\]|[\\s\\S]', record[3])) for record in row['records']]
    if len(src) == 1:
        return [text]
    positions = [0]
    score = 0
    for token in tokens:
        score += weights([token])
        positions.append(score)
    cuts = []
    last = 0
    cum = 0
    for index, s in enumerate(src[:-1]):
        cum += s
        wanted = cum * score / sum(src)
        remaining = len(src) - index - 1
        if len(tokens) - last <= remaining:
            cuts.append(last)
            continue
        a = last + 1
        b = len(tokens) - remaining

        def penalty(k):
            return (abs(positions[k] - wanted) + int(tokens[k] in '，。！？；：、」』）》】）…') * 6 + int(tokens[k - 1] in '「『（《【') * 6, k)
        last = min(range(a, b + 1), key=penalty)
        cuts.append(last)
    points = [0, *cuts, len(tokens)]
    result = [''.join(tokens[a:b]) for a, b in zip(points, points[1:])]
    assert ''.join(result) == text
    return result

def rewrite(data, rows, stats, adjustments):
    _, commands, refs = layout(data)
    starts = list(commands)
    edits = {}
    old_len = {}
    for row in rows:
        target = translated_text(row, adjustments)
        parts = split_text(row, target)
        assert len(parts) == len(row['records'])
        for (off, role, rid, source, _), text in zip(row['records'], parts):
            start = starts[bisect_right(starts, off) - 1]
            op, n, size = commands[start]
            pos = off + 56
            length = u(data, pos - 4)
            assert off - start == (0 if role == 'TEXT' else 12)
            assert op == 1210 and n == 1 if role == 'TEXT' else n == 2
            assert data[pos:pos + length].rstrip(b'\x00').decode('utf-8') == source
            assert u(data, pos - 8) == 1 and u(data, pos - 12) * 4 == length and (not u(data, pos - 16))
            assert pos + length <= start + size, (row['file'], role, hex(start), hex(pos), length, size)
            assert u(data, start + 12) == pos - 16
            assert pos not in edits
            payload = text.encode('utf-8') + b'\x00'
            payload = payload.ljust(len(payload) + 3 & ~3, b'\x00')
            if len(payload) > length:
                stats['expanded_records'] += 1
            edits[pos] = (start, length, payload)
            old_len[pos] = length
            stats['translated_slots'] += 1
        stats['translated_' + row['records'][0][1].lower()] += 1
    boundaries = []
    deltas = []
    delta = 0
    last = 0
    chunks = []
    for pos, (start, length, payload) in sorted(edits.items()):
        assert last <= pos
        chunks.extend((data[last:pos], payload))
        last = pos + length
        delta += len(payload) - length
        boundaries.append(last)
        deltas.append(delta)
    chunks.append(data[last:])
    out = bytearray(b''.join(chunks))

    def position(old):
        ix = bisect_right(boundaries, old) - 1
        return old + (deltas[ix] if ix >= 0 else 0)
    changed_payloads = sorted(edits)

    def assert_not_literal(old):
        ix = bisect_right(changed_payloads, old) - 1
        assert ix < 0 or old >= changed_payloads[ix] + old_len[changed_payloads[ix]], hex(old)
    for field in refs:
        value = u(data, field)
        assert_not_literal(value)
        struct.pack_into('<I', out, position(field), position(value))
    for pos, (start, length, payload) in edits.items():
        struct.pack_into('<I', out, position(start + 8), commands[start][2] + len(payload) - length)
        struct.pack_into('<I', out, position(pos - 12), len(payload) // 4)
        struct.pack_into('<I', out, position(pos - 4), len(payload))
        assert out[position(pos):position(pos) + len(payload)] == payload
    _, after, after_refs = layout(out)
    assert [position(off) for off in starts] == list(after)
    assert [position(off) for off in refs] == after_refs
    for old_offset, new_offset in zip(refs, after_refs):
        assert u(out, new_offset) == position(u(data, old_offset))
    for field in refs:
        struct.pack_into('<I', out, position(field), u(data, field))
    undo = []
    last = 0
    for pos, (start, length, payload) in sorted(edits.items()):
        for field in (start + 8, pos - 12, pos - 4):
            struct.pack_into('<I', out, position(field), u(data, field))
        absolute = position(pos)
        undo.extend((out[last:absolute], data[pos:pos + length]))
        last = absolute + len(payload)
    undo.append(out[last:])
    assert b''.join(undo) == data
    for field in refs:
        struct.pack_into('<I', out, position(field), position(u(data, field)))
    for pos, (start, length, payload) in edits.items():
        struct.pack_into('<I', out, position(start + 8), commands[start][2] + len(payload) - length)
        struct.pack_into('<I', out, position(pos - 12), len(payload) // 4)
        struct.pack_into('<I', out, position(pos - 4), len(payload))
    stats['commands'] += len(commands)
    stats['relocated_references'] += len(refs)
    stats['scripts'] += 1
    return bytes(out)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    root = args.work
    rows = defaultdict(list)
    stats = Counter()
    adjustments = []
    for line in (root / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        rows[row['file']].append(row)
    for name, records in rows.items():
        patched = rewrite((root / 'scripts' / name).read_bytes(), records, stats, adjustments)
        path = root / 'patched_scripts' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(patched)
    assert {(r['file'], r['id']) for r in adjustments} == NAME_EXCEPTIONS
    summary = {'counts': dict(stats), 'name_template_adjustments': adjustments, 'runtime_tested': False}
    (root / 'script_rebuild.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
