"""Rebuild Glass Heart Princess STCM2L scripts while preserving the displayed variants."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import struct
from prepare_ghp_translation import ghp
NAMES = {1: '姬乃', 2: '京子', 3: '京子'}
NAME_REPEAT = ('STORY_01', 'SCRIPT/922.DAT', 303392)
ZERO_WIDTH_ONLY = ('STORY_01', 'SCRIPT/711.DAT', 232364)

def u(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def put(data, offset, value):
    struct.pack_into('<I', data, offset, value)

def layout(data, generation=2):
    assert data.startswith(b'STCM2L')
    export, count, gen, link, z1, z2, z3, z4, z5, z6, z7, z8 = struct.unpack_from('<12I', data, 32)
    assert gen == generation and (not any((z1, z2, z3, z4, z5, z6, z7, z8)))
    assert data[export - 12:export] == b'EXPORT_DATA\x00'
    assert link == export + count * 40 + 16 and data[link - 16:link] == b'COLLECTION_LINK\x00'
    assert len(data) == link + 64 and u(data, link + 4) == len(data)
    assert not any(data[link:link + 4]) and (not any(data[link + 8:]))
    start = data.index(b'CODE_START_') + 16
    pos = start
    commands = {}
    refs = [32, 44, link + 4]
    call_refs = []
    anchors = set()
    while pos < export - 8:
        op, n, size = struct.unpack_from('<3I', data, pos)
        assert 12 + n * 12 <= size and size % 4 == 0 and (pos + size <= export - 8), (hex(pos), hex(op), n, size)
        commands[pos] = (op, n, size)
        anchors.add(pos)
        if (op, n, size) == (0, 0, 16):
            anchors.add(pos + 12)
        if 4096 <= op < 1073741824:
            refs.append(pos)
            call_refs.append(op)
        for field in range(pos + 12, pos + 12 + 12 * n, 12):
            a, b, c = struct.unpack_from('<3I', data, field)
            if 0 < a < 1073741824:
                assert a % 4 == 0 and 80 <= a < export - 8
                refs.append(field)
            if a == 4294967105:
                assert b % 4 == 0 and start <= b < export - 8 and (c == 1073741824)
                refs.append(field + 4)
            elif op == 4294967060 and (a, b, c) == (772, 672, 1073741824):
                assert b < a < start and data[b:b + 12] == struct.pack('<3I', 0, 1, 1)
                assert data[a:a + 12] == struct.pack('<3I', 0, 7, 1)
                refs.append(field + 4)
            else:
                assert b >= 1073741824 or b == 0, (pos, field, a, b, c)
            assert c >= 1073741824 or c == 0, (pos, field, a, b, c)
        pos += size
    assert pos == export - 8 and data[pos:export] == b'RT_DATA\x00'
    assert set(call_refs) <= anchors
    for field in range(export, export + count * 40, 40):
        assert u(data, field) == 0 and u(data, field + 36) in anchors
        _name = data[field + 4:field + 36].split(b'\x00', 1)[0]
        assert _name
        refs.append(field + 36)
    return (commands, refs)

def normalize_translation(row, events):
    target = row['translation']
    loc = (row['archive'], row['file'], row['records'][0][0])
    assert not any((c in target for c in '\r\n\x00')) and (not ghp.RE_STYLE.search(target)), loc
    if '\u200b' in target:
        assert loc == ZERO_WIDTH_ONLY and target.count('\u200b') == 2 and ('表\u200b\u200b情' in target)
        target = target.replace('表\u200b\u200b情', '表情')
        events.append({'archive': loc[0], 'file': loc[1], 'offset': loc[2], 'kind': 'Removed two U+200B inserted within a single word; wording unchanged'})
    return target

def tokenize_name(row, target, events):
    loc = (row['archive'], row['file'], row['records'][0][0])
    slots = []
    for index, (_, text, *_) in enumerate(row['records']):
        slots.extend(((int(m[1]), index) for m in ghp.RE_NAME_INLINE.finditer(text)))
    if not slots:
        return (list(target), {})
    if loc == NAME_REPEAT:
        assert [k for k, _ in slots] == [1, 2]
        events.append({'archive': loc[0], 'file': loc[1], 'offset': loc[2], 'kind': 'Existing translation repeats the full name; both occurrences use the original dynamic surname and given-name slots'})
        slots = slots * 2
    tokens = []
    anchors = {}
    last = 0
    for name_id, record in slots:
        word = NAMES[name_id]
        pos = target.find(word, last)
        if pos < 0:
            raise ValueError((loc, slots, target, last))
        tokens.extend(target[last:pos])
        anchors[len(tokens)] = record
        tokens.append(f'#Name[{name_id}]')
        last = pos + len(word)
    tokens.extend(target[last:])
    for name in {NAMES[n] for n, _ in slots}:
        assert target.count(name) == sum((NAMES[n] == name for n, _ in slots))
    return (tokens, anchors)

def render(row, events):
    loc = (row['archive'], row['file'], row['records'][0][0])
    original = row['records']
    target = normalize_translation(row, events)
    tokens, names = tokenize_name(row, target, events)
    n = len(tokens)
    count = len(original)
    assert n > 0
    lengths = [max(1, len(ghp.transform(v[1]))) for v in original]
    points = [0]
    want = 0
    for index in range(count - 1):
        want += lengths[index]
        goal = n * want / sum(lengths)
        low = 1 + max((at for at, j in names.items() if j <= index), default=-1)
        high = min((at for at, j in names.items() if j > index), default=n)
        low = max(low, points[-1])
        assert low <= high, (loc, index, names)
        if n >= count:
            a = max(low, points[-1] + 1)
            b = min(high, n - count + index + 1)
            if a <= b:
                low, high = (a, b)

        def weight(j):
            return (abs(j - goal) + int(j < n and j > 0 and (tokens[j] in '，。！？；：、」』）》】）…')) * 4 + int(j < n and j > 0 and (tokens[j - 1] in '「『（《【')) * 4, j)
        points.append(min(range(low, high + 1), key=weight))
    points.append(n)
    parts = []
    for index, (a, b) in enumerate(zip(points, points[1:])):
        orig = original[index][1]
        text = ''.join(tokens[a:b])
        prefix = []
        for at, j in names.items():
            if a <= at < b:
                assert index == j, (loc, index, at, j)
        for m in ghp.RE_STYLE.finditer(orig):
            mark = m[0]
            if ghp.RE_NAME_INLINE.fullmatch(mark):
                continue
            prior = ghp.RE_STYLE.sub('', orig[:m.start()])
            if not prior:
                prefix.append(mark)
            else:
                assert loc == ('STORY_02', 'SCRIPT/210.DAT', 225128) and prior == '「' and text.startswith('「'), (loc, orig, text)
                assert mark == '#NextSpace[-20.0]'
                text = text[:1] + mark + text[1:]
        parts.append(''.join(prefix) + text)
    actual = ''.join(parts)
    expanded = ghp.RE_NAME_INLINE.sub(lambda m: NAMES[int(m[1])], actual)
    assert ghp.RE_STYLE.sub('', expanded) == target
    return parts

def rewrite(source, rows, stats, events):
    commands, refs = layout(source)
    starts = list(commands)
    edits = {}
    adjust = Counter()
    for row in rows:
        parts = render(row, events)
        for (field, original, k, role), target in zip(row['records'], parts):
            owner = starts[bisect_right(starts, field) - 1]
            op, np, size = commands[owner]
            kind, words, active, length = struct.unpack_from('<4I', source, field)
            at = field + 16
            assert kind == 0 and active == 1 and (length == words * 4) and (length > 0)
            assert owner + 12 + np * 12 <= field and at + length <= owner + size
            assert source[at:at + length].rstrip(b'\x00').decode('utf-8') == original
            assert at not in edits
            if k in (1, 2):
                assert np == k and field == owner + 12 + 12 * np and (u(source, owner + 12) == field)
            payload = target.encode('utf-8') + b'\x00'
            payload = payload.ljust(len(payload) + 3 & ~3, b'\x00')
            delta = len(payload) - length
            adjust[owner] += delta
            edits[at] = (length, payload)
            stats['expanded_slots'] += delta > 0
            stats['text_slots'] += 1
            stats['empty_slots'] += not target
        stats['groups'] += 1
    changed = sorted(edits)
    chunks = []
    ends = []
    deltas = []
    last = 0
    delta = 0
    for at in changed:
        length, payload = edits[at]
        assert last <= at
        chunks.extend((source[last:at], payload))
        last = at + length
        delta += len(payload) - length
        ends.append(last)
        deltas.append(delta)
    chunks.append(source[last:])
    out = bytearray(b''.join(chunks))

    def position(old):
        idx = bisect_right(ends, old) - 1
        return old + (deltas[idx] if idx >= 0 else 0)
    writes = {}
    for field in refs:
        old = u(source, field)
        i = bisect_left(changed, old) - 1
        assert i < 0 or old >= ends[i], (hex(field), hex(old), hex(changed[i]), hex(ends[i]))
        assert old not in edits, (hex(field), hex(old))
        writes[field] = position(old)
    for owner, delta in adjust.items():
        writes[owner + 8] = commands[owner][2] + delta
    for at, (length, payload) in edits.items():
        writes[at - 12] = len(payload) // 4
        writes[at - 4] = len(payload)
    for location, new in writes.items():
        put(out, position(location), new)
    cmds, ref2 = layout(out)
    assert [position(k) for k in starts] == list(cmds)
    assert [position(k) for k in refs] == ref2
    for field in refs:
        assert u(out, position(field)) == position(u(source, field))
    for field in writes:
        put(out, position(field), u(source, field))
    rebuilt = []
    last = 0
    for at in changed:
        length, payload = edits[at]
        new = position(at)
        assert out[new:new + len(payload)] == payload
        rebuilt.extend((out[last:new], source[at:at + length]))
        last = new + len(payload)
    rebuilt.append(out[last:])
    assert b''.join(rebuilt) == source
    for field, new in writes.items():
        put(out, position(field), new)
    stats['commands'] += len(commands)
    stats['typed_references'] += len(refs)
    stats['modified_scripts'] += 1
    return bytes(out)

def aligned(work):
    scripts = defaultdict(list)
    with (work / 'aligned_rows.jsonl').open(encoding='utf-8') as rows:
        for line in rows:
            row = json.loads(line)
            scripts[row['archive'], row['file']].append(row)
    return scripts

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    stats = Counter()
    events = []
    for (archive, path), rows in aligned(a.work).items():
        try:
            result = rewrite((a.work / 'scripts' / archive / path).read_bytes(), rows, stats, events)
        except Exception as error:
            raise ValueError((archive, path, error)) from error
        out = a.work / 'patched_scripts' / archive / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(result)
    assert stats['groups'] == 36009 and len(events) == 2
    summary = {'counts': dict(stats), 'reviewed_adaptations': events, 'runtime_tested': False}
    (a.work / 'script_rebuild.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
