"""Retain Sorayume's SCR2 controls, name slots and 8-bit instruction sizes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import defaultdict, Counter
import hashlib
import json
from pathlib import Path
from functools import lru_cache
import re
import struct
from audit_sorayume import sora, archive
from build_distortedcode_zh import pack_archive
CONTROL = re.compile('@GameFirst|@u[0-9A-Fa-f]{6}|@[r0y]|\\\\[nc]|%s')
EMPHASIS = _ptp_config.value('emphasis_1d7768b0fb')
SPELLINGS = _ptp_config.value('text_mapping_8e3954bec1')
NAME_PRONOUNS = _ptp_config.value('name_pronouns_990c874bfa')
SPEAKER_LABEL_SLOT = '2402'
SPEAKER_LABEL_TRANSLATIONS = _ptp_config.value('speaker_label_translations_61db251913')

def operands(code, offset, size):
    end = offset + size
    p = offset + 5
    values = []
    while p < end:
        kind = code[p]
        p += 1
        if kind == 3:
            q = code.index(0, p, end)
            value = code[p:q]
            p = q + 1
        else:
            n = sora.D.SIZES[kind]
            value = code[p:p + n]
            assert len(value) == n
            p += n
        values.append((kind, value))
    assert p == end
    return values

def name_parts(text, slots):
    found = []
    cursor = 0
    for slot in slots:
        matches = []
        for name in SPELLINGS[slot]:
            start = text.find(name, cursor)
            if start >= 0:
                matches.append((start, -len(name), name))
        if not matches:
            raise ValueError((slots, text, cursor))
        pos, _, name = min(matches)
        found.append((pos, pos + len(name), name))
        cursor = pos + len(name)
    return found

def translated(row, stats, events):
    original = row['original']
    target = row['translation']
    slots = row.get('name_slots', [])
    if (row['script'], row['id']) in NAME_PRONOUNS and row['op'] == 252:
        before, after = NAME_PRONOUNS[row['script'], row['id']]
        assert target.count(before) == 1
        target = target.replace(before, after)
        events.append({'script': row['script'], 'id': row['id'], 'kind': 'pronoun restored as original dynamic name', 'old': before, 'new': after})
    assert target and (not re.search('[@\\\\\\r\\n\\x00\\u200b]', target))
    markers = list(CONTROL.finditer(original))
    assert len(slots) == original.count('%s')
    if row['op'] in (90, 252):
        assert len(markers) == len(list(re.finditer('%s|@[A-Za-z0-9]+|\\\\[a-zA-Z]', original)))
    elif row['op'] == 240 and '@GameFirst' in original:
        assert original.count('@GameFirst') == 1 and (not slots)
        slots = ['1802']
    ns = name_parts(target, slots)
    fixed = {}
    count = 0
    for ix, m in enumerate(markers):
        if m[0] in ('%s', '@GameFirst'):
            fixed[ix] = ns[count][:2]
            count += 1
    marked = [(ix, m) for ix, m in enumerate(markers) if m[0] == '@r']
    for ix, m in marked:
        close = next((k for k in range(ix + 1, len(markers)) if markers[k][0] == '@0'), None)
        if close is None:
            continue
        assert close == ix + 1
        source = original[m.end():markers[close].start()]
        value = EMPHASIS[source]
        assert target.count(value) == 1
        a = target.index(value)
        fixed[ix] = (a, a)
        fixed[close] = (a + len(value), a + len(value))
        stats['emphasized_spans'] += 1
    for ix, m in enumerate(markers):
        if ix in fixed:
            continue
        if not sora.clean(original[:m.start()]):
            fixed[ix] = (0, 0)
        elif not sora.clean(original[m.end():]):
            fixed[ix] = (len(target), len(target))
    cursor = 0
    source_pos = 0
    parts = []
    for ix, m in enumerate(markers):
        if ix in fixed:
            left, right = fixed[ix]
        else:
            stop = next((k for k in range(ix + 1, len(markers)) if k in fixed), None)
            hi = fixed[stop][0] if stop is not None else len(target)
            src_hi = markers[stop].start() if stop is not None else len(original)
            goal = cursor + (hi - cursor) * (m.start() - source_pos) / max(1, src_hi - source_pos)
            choices = [x for x in range(cursor, hi + 1) if not any((a < x < b for a, b, *_ in ns))]
            left = min(choices, key=lambda p: (abs(p - goal) + 2 * (p < len(target) and target[p] in '，。！？、」』'), p))
            right = left
        assert cursor <= left <= right <= len(target), (row['script'], row['id'], target, original)
        parts.extend((target[cursor:left], m[0]))
        cursor = right
        source_pos = m.end()
    parts.append(target[cursor:])
    result = ''.join(parts)
    expected = CONTROL.findall(original)
    assert CONTROL.findall(result) == expected
    assert result.count('%s') == len(row.get('name_slots', []))
    restored = []
    cursor = 0
    ni = 0
    for m in CONTROL.finditer(result):
        restored.append(result[cursor:m.start()])
        if m[0] in ('%s', '@GameFirst'):
            restored.append(ns[ni][2])
            ni += 1
        cursor = m.end()
    restored.append(result[cursor:])
    assert ''.join(restored) == target
    stats['name_slots'] += len(ns)
    stats['controls'] += len(markers)
    if '7c04' in slots:
        events.append({'script': row['script'], 'id': row['id'], 'kind': 'dynamic nickname spelling preserved', 'spellings': [x[2] for x in ns]})
    return result

def encode_extra(row, events):
    original = ''.join(row['original'])
    target = row['translation']
    tokens = re.findall('[*@]', original)
    if not tokens:
        return target
    slots = ['1802' if x == '*' else '0c02' for x in tokens]
    if (row['script'], row['line']) == ('omake/08st.dat', 25):
        assert tokens == ['*', '*'] and target.count('守永') == 3
        tokens = ['*'] * 3
        slots = ['1802'] * 3
        events.append({'script': row['script'], 'paragraph': row['line'], 'kind': 'existing translation repeats surname three times; all occurrences remain dynamic'})
    spans = name_parts(target, slots)
    result = []
    last = 0
    for (a, b, name), symbol in zip(spans, tokens):
        result.extend((target[last:a], symbol))
        last = b
    result.append(target[last:])
    output = ''.join(result)
    check = []
    last = 0
    ix = 0
    for m in re.finditer('[*@]', output):
        check.extend((output[last:m.start()], spans[ix][2]))
        last = m.end()
        ix += 1
    check.append(output[last:])
    assert ''.join(check) == target
    assert output.count('*') + output.count('@') == len(tokens)
    return output

def translate_speaker_label(text):
    padding = '\u3000 '
    prefix_length = len(text) - len(text.lstrip(padding))
    suffix_start = len(text.rstrip(padding))
    core = text[prefix_length:suffix_start]
    return text[:prefix_length] + SPEAKER_LABEL_TRANSLATIONS.get(core, core) + text[suffix_start:]

def prepare(work):
    r = work / 'resources'
    entries, data = archive.load(r / 'SCRDATA.BIN', r / 'SCRDATA.ARC')
    scripts = {e['name']: archive.unpack_entry(data, e) for e in entries}
    replacements = defaultdict(dict)
    stats = Counter()
    events = []
    extras = defaultdict(list)
    rows = [json.loads(l) for l in (work / 'aligned_rows.jsonl').open(encoding='utf-8')]
    for row in rows:
        if row['op'] == -1:
            extras[row['script']].append(encode_extra(row, events))
            stats['extra_paragraphs'] += 1
            continue
        if row['op'] == 92:
            raw = row['original']
            sep = row['separator']
            body, delimiter, flag = raw.rpartition(sep)
            assert delimiter and (not re.search('[,:%@\\\\\\x00]', row['translation']))
            target = row['translation'] + delimiter + flag
        else:
            target = translated(row, stats, events)
        pos = row.get('text_offset', row['offset'])
        key = (pos, row['operand'])
        name = row['script']
        if key in replacements[name]:
            assert replacements[name][key] == target, (name, key)
        replacements[name][key] = target
        stats[f"translated_{row['op']:02x}"] += 1
    for name, code in scripts.items():
        rows, error = sora.D.disasm(code)
        assert not error, (name, error)
        for offset, op, size, ident, ops in rows:
            if op != 253 or not any((kind == 6 and value == SPEAKER_LABEL_SLOT for kind, value in ops)):
                continue
            for operand, (kind, value) in enumerate(ops):
                if kind != 3:
                    continue
                target = translate_speaker_label(value)
                if target != value:
                    key = (offset, operand)
                    if key in replacements[name]:
                        assert replacements[name][key] == target, (name, key)
                    replacements[name][key] = target
                    stats['translated_speaker_labels'] += 1
                break
    for file, paragraphs in extras.items():
        assert len(paragraphs) > 0
        path = work / 'extra_ready' / Path(file).name
        path.parent.mkdir(exist_ok=True)
        path.write_text('\r\n\r\n'.join(paragraphs) + '\r\n', encoding='utf-8', newline='')
    out = work / 'script_targets'
    out.mkdir(exist_ok=True)
    targets = []
    for name, values in replacements.items():
        for (pos, index), text in values.items():
            targets.append({'script': name, 'offset': pos, 'operand': index, 'text': text})
    required = set((c for r in targets for c in r['text'] if ord(c) >= 32))
    for seq in extras.values():
        required.update((c for v in seq for c in v if ord(c) >= 32))
    required.update(''.join(sora.NAME_SLOTS.values()))
    (out / 'required_characters.txt').write_text(''.join(sorted(required)), encoding='utf-8')
    (out / 'targets.json').write_text(json.dumps(targets, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (out / 'summary.json').write_text(json.dumps({'counts': stats, 'events': events}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native name and markup targets verified', dict(stats), 'unique targets', len(targets), flush=True)
    return (scripts, replacements)

def decode(raw, extension):
    reverse = {bytes.fromhex(r['code']): r['char'] for r in extension}
    out = []
    p = 0
    while p < len(raw):
        width = 2 if 129 <= raw[p] <= 159 or 224 <= raw[p] <= 252 else 1
        code = raw[p:p + width]
        out.append(reverse[code] if code in reverse else code.decode('cp932'))
        p += width
    return ''.join(out)

def soft_wrap(text, width):
    lines = []
    start = 0
    used = 0
    for n, c in enumerate(text):
        cost = 4 if c in '*@' else 1 if ord(c) < 128 else 2
        if n > start and used + cost > width:
            if c in '，。！？、」』）…' and n - start > 1:
                lines.append(text[start:n - 1])
                start = n - 1
                used = 2
            else:
                lines.append(text[start:n])
                start = n
                used = 0
        used += cost
    if start < len(text):
        lines.append(text[start:])
    assert ''.join(lines) == text
    return lines

def compile_scripts(work):
    source = work / 'resources'
    entries, data = archive.load(source / 'SCRDATA.BIN', source / 'SCRDATA.ARC')
    font = json.loads((work / 'fonts_ready/proof.json').read_text('utf-8'))
    codes = {c: bytes.fromhex(b) for c, b in font['character_encoding'].items()}

    def encode(text):
        value = b''.join((codes[c] if c in codes else c.encode('cp932') for c in text))
        assert decode(value, font['extension']) == text
        return value
    edits = defaultdict(dict)
    stats = Counter()
    checked = []
    for row in json.loads((work / 'script_targets/targets.json').read_text('utf-8')):
        edits[row['script']][row['offset'], row['operand']] = row['text']
    outputs = {}
    changed = {}
    for entry in entries:
        name = entry['name']
        original = archive.unpack_entry(data, entry)
        rows, error = sora.D.disasm(original)
        assert not error
        out = bytearray(original[:16])
        expected = []
        pending = dict(edits[name])
        for offset, op, n, ident, _ in rows:
            raw = operands(original, offset, n)
            body = bytearray()
            new_ops = []
            for oi, (kind, value) in enumerate(raw):
                text = pending.pop((offset, oi), None)
                if text is not None:
                    assert kind == 3
                    value = encode(text)
                    stats['modified_text_slots'] += 1
                body.append(kind)
                body.extend(value)
                if kind == 3:
                    body.append(0)
                new_ops.append((kind, value))
            length = 5 + len(body)
            assert length <= 255, (name, ident, length)
            out.extend(struct.pack('<HBH', op, length, ident))
            out.extend(body)
            expected.append(new_ops)
        assert not pending
        out.extend(original[rows[-1][0] + rows[-1][2] if rows else 16:])
        actual, error = sora.D.disasm(out)
        assert not error and len(actual) == len(rows)
        for a, b, c in zip(rows, actual, expected):
            assert (a[1], a[3]) == (b[1], b[3])
            assert operands(out, b[0], b[2]) == c
        stats['verified_instructions'] += len(rows)
        stats['modified_scripts'] += original != out
        outputs[name] = bytes(out)
    idx, payload = pack_archive(entries, outputs)
    out = work / 'script_ready'
    out.mkdir(exist_ok=True)
    (out / 'SCRDATA.BIN').write_bytes(idx)
    (out / 'SCRDATA.ARC').write_bytes(payload)
    re_entries, re_data = archive.load(out / 'SCRDATA.BIN', out / 'SCRDATA.ARC')
    assert all((archive.unpack_entry(re_data, e) == outputs[e['name']] for e in re_entries))
    files = {}
    for path in sorted((work / 'extra_ready').glob('*.dat')):
        raw = (work / 'resources/omake' / path.name).read_bytes().decode('cp932')
        width = max((sum((1 if ord(c) < 128 else 2 for c in line)) for line in raw.split('\r\n') if line.strip()))
        text = path.read_bytes().decode('utf-8')
        paragraphs = text.split('\r\n\r\n')
        assert paragraphs[-1].endswith('\r\n')
        paragraphs[-1] = paragraphs[-1].removesuffix('\r\n')
        assert all(paragraphs)
        new = '\r\n\r\n'.join(('\r\n'.join(soft_wrap(p, width)) for p in paragraphs)) + '\r\n'
        target = out / 'omake' / path.name
        target.parent.mkdir(exist_ok=True)
        encoded = encode(new)
        target.write_bytes(encoded)
        assert decode(encoded, font['extension']) == new
        files[path.name] = {'source_sha256': hashlib.sha256((work / 'resources/omake' / path.name).read_bytes()).hexdigest(), 'output_sha256': hashlib.sha256(encoded).hexdigest(), 'paragraphs': len(paragraphs), 'max_width': width}
        stats['verified_extra_paragraphs'] += len(paragraphs)
    expected_text_slots = sum((len(values) for values in edits.values()))
    assert stats['modified_text_slots'] == expected_text_slots and stats['verified_instructions'] == 224374 and (stats['verified_extra_paragraphs'] == 1768)
    receipt = {'counts': stats, 'extras': files, 'runtime_tested': False}
    (out / 'proof.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Original-engine script and extras verified', dict(stats), flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--compile', action='store_true')
    a = p.parse_args()
    if a.compile:
        compile_scripts(a.work)
    else:
        prepare(a.work)
