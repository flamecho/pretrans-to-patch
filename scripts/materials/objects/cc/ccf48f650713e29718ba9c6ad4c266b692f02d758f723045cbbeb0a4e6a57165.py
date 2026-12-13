"""Rewrite native CP932 STCM dialogue with typed relocation and exact reversal."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
from ghp_stcm_rewrite import layout
from audit_senjou import enbu
from senjou_names import DEFAULT_NAME_FIELDS
LINE_LIMIT = 25
CLOSERS = '，。！？、；：」』）】》〉〗〙〛,.!?;:)]}»”’'
OPENERS = '「『（【《〈〖〘〚([{«“‘'

def u(data, p):
    return struct.unpack_from('<I', data, p)[0]

def put(data, p, value):
    struct.pack_into('<I', data, p, value)

def split(text, weights, anchors=None, width=None, limit=1665):
    anchors = anchors or {}
    tokens = re.findall('#Name\\[1\\]|[\\s\\S]', text)
    n = len(tokens)
    cuts = [0]
    total = sum(weights)
    progress = 0
    assert total
    widths = [0]
    for token in tokens:
        widths.append(widths[-1] + (width(token) if width else 0))
    for ix, weight in enumerate(weights[:-1], 1):
        progress += weight
        goal = n * progress / total
        lo = cuts[-1]
        hi = n
        lo = max(lo, 1 + max((at for at, j in anchors.items() if j < ix), default=-1))
        hi = min(hi, min((at for at, j in anchors.items() if j >= ix), default=n))
        if n >= len(weights):
            a = max(lo, cuts[-1] + 1)
            b = min(hi, n - (len(weights) - ix))
            if a <= b:
                lo, hi = (a, b)
        assert lo <= hi, (text, weights)

        def penalty(k):
            return (abs(k - goal) + 8 * (k < n and tokens[k] in '，。！？、；：」』）') + 8 * (k > 0 and tokens[k - 1] in '「『（'), k)
        candidates = [k for k in range(lo, hi + 1) if widths[k] - widths[cuts[-1]] <= limit and widths[-1] - widths[k] <= limit * (len(weights) - ix)]
        assert candidates, (text, weights, lo, hi)
        cuts.append(min(candidates, key=penalty))
    cuts.append(n)
    result = [''.join(tokens[a:b]) for a, b in zip(cuts, cuts[1:])]
    assert ''.join(result) == text
    for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
        assert widths[b] - widths[a] <= limit
        for at, owner in anchors.items():
            if a <= at < b:
                assert j == owner
    return result

def line_tokens(text):
    return re.findall('#Name\\[1\\]|[\\s\\S]', text)

def wrap25(text):
    tokens = line_tokens(text)
    lines = []
    start = 0
    while start < len(tokens):
        end = min(start + LINE_LIMIT, len(tokens))
        if end < len(tokens):
            if tokens[end] in CLOSERS and end - start > 1:
                end -= 1
            elif tokens[end - 1] in OPENERS and end - start > 1:
                end -= 1
        if end <= start:
            end = min(start + LINE_LIMIT, len(tokens))
        lines.append(''.join(tokens[start:end]))
        start = end
    assert ''.join(lines) == text and all((len(line_tokens(line)) <= LINE_LIMIT for line in lines))
    return lines

def normalized(row, stats, events):
    tr = row['translation']
    raw = ''.join((r[4] for r in row['records']))
    assert tr and (not re.search('[\\x00-\\x1f\\u200b#]', tr)), (row['file'], tr)
    if '#Name' in raw:
        names = enbu.RE_NAME.findall(raw)
        assert set(names) == {'1'} and tr.count('兰') == len(names), (row['file'], raw, tr)
        tr = tr.replace('兰', '#Name[1]')
        stats['dynamic_slots'] += len(names)
    else:
        assert not enbu.RE_NAME.search(tr)
    controls = re.findall('[\\x00-\\x1f\\x7f]', raw)
    if controls:
        assert Path(row['file']).name == '875' and controls == ['\t'], (row['file'], raw)
        original = raw.index('\t')
        at = round(len(tr) * original / len(raw))
        tr = tr[:at] + '\t' + tr[at:]
        events.append({'script': row['file'], 'kind': 'Retained original single tab', 'source': raw, 'target': tr})
    return tr

def rewrite(original, rows, encode, stats, events, width=None, field_edits=()):
    commands, refs = layout(original, 1)
    points = list(commands)
    edits = {}
    delta_by_cmd = Counter()
    insertions = {}
    for field in field_edits:
        command_offset = field['command_offset']
        data_at = field['data_offset']
        assert command_offset in commands
        opcode, parameter_count, command_size = commands[command_offset]
        assert opcode == 1471 and parameter_count == 2 and (data_at - 16 >= command_offset + 12)
        header = data_at - 16
        length = u(original, data_at - 4)
        assert (u(original, header), u(original, header + 4), u(original, header + 8), length) == (0, length // 4, 1, length)
        assert length == 8 and data_at + length + 4 == command_offset + command_size
        assert original[data_at:data_at + length].split(b'\x00', 1)[0].decode('cp932') == field['source']
        assert data_at not in edits
        payload = encode(field['translation']) + b'\x00'
        assert len(payload) <= length
        edits[data_at] = (length, payload.ljust(length, b'\x00'))
        stats['default_name_fields'] += 1
        events.append({'script': field['file'], 'offset': data_at, 'command_offset': command_offset, 'kind': 'Translated default player name while preserving its typed field size', 'source': field['source'], 'translation': field['translation']})
    for row in rows:
        target = normalized(row, stats, events)
        if row.get('category') == 'chapter':
            source = ''.join((record[4] for record in row['records']))
            assert width(target) <= width(source), (row['file'], source, target, width(source), width(target))
        weights = [max(1, len(enbu.clean(rec[4]))) for rec in row['records']]
        owners = [j for j, r in enumerate(row['records']) for _ in enbu.RE_NAME.finditer(r[4])]
        token_offsets = [i for i, t in enumerate(re.findall('#Name\\[1\\]|[\\s\\S]', target)) if t == '#Name[1]']
        assert len(owners) == len(token_offsets)
        extra_parts = []
        if row['kind'] == 'B':
            wrapped = wrap25(target)
            parts = wrapped[:len(weights)]
            parts.extend([''] * (len(weights) - len(parts)))
            extra_parts = wrapped[len(weights):]
            stats['body_output_lines'] += len(wrapped)
            stats['max_body_line_chars'] = max(stats['max_body_line_chars'], max(map(lambda line: len(line_tokens(line)), wrapped)))
            stats['wrapped_body_groups'] += len(wrapped) > len(weights)
        else:
            parts = split(target, weights, dict(zip(token_offsets, owners)), width)
        for (off, kind, k, end, source), text in zip(row['records'], parts):
            assert off in commands
            op, np, size = commands[off]
            assert np == k and op == kind
            data_at = off + 28 + 12 * k
            field = data_at - 16
            length = u(original, data_at - 4)
            assert data_at + length == end <= off + size and original[data_at:end].rstrip(b'\x00').decode('cp932') == source
            assert (u(original, field), u(original, field + 4), u(original, field + 8)) == (0, length // 4, 1)
            value = encode(text) + b'\x00'
            value = value.ljust(len(value) + 3 & ~3, b'\x00')
            if data_at in edits:
                assert row['kind'] == 'O' and edits[data_at] == (length, value), (row['file'], off)
                stats['duplicate_choice_occurrences'] += 1
                events.append({'script': row['file'], 'offset': off, 'kind': 'Repeated extraction of the same physical choice slot; identical target written once'})
                continue
            edits[data_at] = (length, value)
            delta_by_cmd[off] += len(value) - length
            stats['expanded_slots'] += len(value) > length
            stats['text_slots'] += 1
            stats['empty_slots'] += not text
            stats[{'B': 'unique_body_slots', 'O': 'unique_choices', 'N': 'unique_name_slots', 'C': 'unique_chapter_slots'}[row['kind']]] += 1
        if extra_parts:
            off, kind, k, end, source = row['records'][-1]
            op, np, size = commands[off]
            assert op == 1210 and np == 1 and (original[end:off + size] == b'\x00' * 4) and (u(original, off + 12) == off + 24)
            assert off + size not in edits and off + size not in insertions
            extra = []
            for text in extra_parts:
                value = encode(text) + b'\x00'
                value = value.ljust(len(value) + 3 & ~3, b'\x00')
                command = bytearray(original[off:off + 24]) + bytearray(struct.pack('<4I', 0, len(value) // 4, 1, len(value))) + value + b'\x00' * 4
                put(command, 8, len(command))
                put(command, 12, 0)
                extra.append(command)
            insertions[off + size] = extra
            edits[off + size] = (0, b''.join(extra))
            events.append({'script': row['file'], 'offset': off, 'insert_before': off + size, 'kind': 'Added native same-frame BODY soft line without adding wait or voice commands', 'lines': len(extra), 'parts': parts + extra_parts})
            stats['inserted_soft_lines'] += len(extra)
        stats[{'B': 'body_groups', 'O': 'choices', 'N': 'name_groups', 'C': 'chapter_groups'}[row['kind']]] += 1
        category = row.get('category', 'name')
        stats[{'story': 'story_groups', 'system_notice': 'system_notice_groups', 'chapter': 'chapter_category_groups', 'name': 'name_category_groups'}[category]] += 1
    offsets = sorted(edits)
    ends = []
    cumulative = []
    d = 0
    chunks = []
    last = 0
    for at in offsets:
        length, value = edits[at]
        chunks.extend((original[last:at], value))
        last = at + length
        ends.append(last)
        d += len(value) - length
        cumulative.append(d)
    chunks.append(original[last:])
    output = bytearray(b''.join(chunks))

    def translate(p):
        ix = bisect_right(ends, p) - 1
        return p + (cumulative[ix] if ix >= 0 else 0)
    extra_commands = []
    extra_refs = []
    for anchor, sequence in insertions.items():
        start = translate(anchor) - len(edits[anchor][1])
        patched = []
        for command in sequence:
            put(command, 12, start + 24)
            output[start:start + len(command)] = command
            extra_commands.append(start)
            extra_refs.append(start + 12)
            patched.append(command)
            start += len(command)
        edits[anchor] = (0, b''.join(patched))
    writes = {}
    for field in refs:
        target = u(original, field)
        ix = bisect_left(offsets, target) - 1
        assert ix < 0 or target >= ends[ix], (hex(field), hex(target))
        assert target not in edits or edits[target][0] == 0
        writes[field] = translate(target)
    writes.update({p + 8: commands[p][2] + d for p, d in delta_by_cmd.items()})
    for at, (old_length, value) in edits.items():
        if old_length:
            writes[at - 12] = len(value) // 4
            writes[at - 4] = len(value)
    for p, value in writes.items():
        put(output, translate(p), value)
    new_commands, new_refs = layout(output, 1)
    assert list(new_commands) == sorted([translate(p) for p in points] + extra_commands)
    extra_ref_set = set(extra_refs)
    assert [p for p in new_refs if p not in extra_ref_set] == [translate(p) for p in refs]
    for p in extra_refs:
        assert u(output, p) == p + 12
    for p in refs:
        assert u(output, translate(p)) == translate(u(original, p))
    for p in writes:
        put(output, translate(p), u(original, p))
    reverse = []
    last = 0
    for at in offsets:
        length, value = edits[at]
        p = translate(at) - (len(value) if not length else 0)
        assert output[p:p + len(value)] == value
        reverse.extend((output[last:p], original[at:at + length]))
        last = p + len(value)
    reverse.append(output[last:])
    assert b''.join(reverse) == original
    for p, value in writes.items():
        put(output, translate(p), value)
    stats['commands'] += len(commands)
    stats['references'] += len(refs)
    stats['scripts'] += 1
    return bytes(output)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    w = p.parse_args().work
    font = json.loads((w / 'font_ready/proof.json').read_text('utf-8'))
    encoding = {c: bytes.fromhex(b) for c, b in font['encoding'].items()}
    reverse = {bytes.fromhex(r['code']): r['char'] for r in font['extension']}

    def decode(raw):
        out = []
        p = 0
        while p < len(raw):
            width = 2 if 129 <= raw[p] <= 159 or 224 <= raw[p] <= 252 else 1
            value = raw[p:p + width]
            out.append(reverse[value] if value in reverse else value.decode('cp932'))
            p += width
        return ''.join(out)

    def encode(text):
        raw = b''.join((encoding[c] if c in encoding else c.encode('cp932') for c in text))
        assert decode(raw) == text
        return raw
    from bws_ffu_font import read_uf
    atlas = read_uf((w / 'font_ready/msgfont.ffu').read_bytes())
    widths = {c: atlas.glyphs[atlas.mapping[int.from_bytes(code, 'big')]][0] for c, code in encoding.items()}

    def width(text):
        return sum((widths[c] for c in text.replace('#Name[1]', 'ラン').replace('\t', '')))
    groups = defaultdict(list)
    for line in (w / 'aligned_rows.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        groups[r['file']].append(r)
    name_count = 0
    for line in (w / 'name_rows.jsonl').open(encoding='utf-8'):
        r = json.loads(line)
        groups[r['file']].append(r)
        name_count += 1
    stats = Counter()
    events = []
    hashes = {}
    for name, rows in groups.items():
        raw = (w / 'scripts' / Path(name).name).read_bytes()
        field_edits = [field for field in DEFAULT_NAME_FIELDS if field['file'] == name]
        try:
            patched = rewrite(raw, rows, encode, stats, events, width, field_edits)
        except Exception as error:
            raise ValueError((name, error)) from error
        p = w / 'scripts_ready' / name
        p.parent.mkdir(exist_ok=True, parents=True)
        p.write_bytes(patched)
        hashes[name] = hashlib.sha256(patched).hexdigest()
    assert stats['body_groups'] == 52614 and stats['choices'] == 396 and (stats['dynamic_slots'] == 8)
    assert stats['story_groups'] == 36042 and stats['system_notice_groups'] == 16968
    assert stats['chapter_groups'] == 24611 and stats['unique_chapter_slots'] == 24611
    assert stats['name_groups'] == name_count and stats['unique_name_slots'] == name_count
    assert stats['duplicate_choice_occurrences'] == 28 and stats['unique_choices'] == 368
    assert stats['default_name_fields'] == len(DEFAULT_NAME_FIELDS)
    assert stats['max_body_line_chars'] <= LINE_LIMIT
    out = {'counts': dict(stats), 'events': events, 'script_sha256': hashes, 'runtime_tested': False}
    (w / 'scripts_ready/proof.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('CP932 native scripts readback PASS', dict(stats), flush=True)
if __name__ == '__main__':
    main()
