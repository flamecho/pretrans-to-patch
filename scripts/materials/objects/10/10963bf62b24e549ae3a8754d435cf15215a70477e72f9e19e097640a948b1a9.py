# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract Bloody Call (PC-JP) WSC messages and story choices from Rio.arc.

This release uses 9-byte ARC member names (17-byte entries). The WSC
instruction table is the older Will variant, including op4B's 16 operands.
Only script data is read. Source literal names are retained; ruby readings,
layout newlines and %K%P are interpreted using the verified display rules.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import struct
import advhd
GENERIC = dict(advhd.GENERIC)
GENERIC.update({50: 2, 120: 8, 121: 1})
STRING = dict(advhd.STRING)
STRING[113] = 0
DOUBLE = dict(advhd.DOUBLESTRING)
RUBY = re.compile('\\{([^{}:]+):([^{}]*)\\}')

def arc_entries(data):
    groups = struct.unpack_from('<I', data)[0]
    assert groups == 1, "Expected this release's single WSC group"
    ext, count, table = struct.unpack_from('<4sII', data, 4)
    assert ext == b'WSC\x00' and table == 16
    end_table = table + count * 17
    entries = []
    for k in range(count):
        name, size, offset = struct.unpack_from('<9sII', data, table + 17 * k)
        name = name.rstrip(b'\x00').decode('cp932', errors='strict')
        assert re.fullmatch('[A-Z0-9_]+', name), name
        assert offset >= end_table and offset + size <= len(data), name
        entries.append({'name': name, 'size': size, 'offset': offset})
    assert len({e['name'] for e in entries}) == len(entries)
    cursor = end_table
    for e in sorted(entries, key=lambda e: e['offset']):
        assert e['offset'] == cursor, ('archive gap/overlap', e)
        cursor += e['size']
    assert cursor == len(data), 'Unconsumed ARC payload'
    return entries

def parse_script(data, source):
    i = 0
    records = []

    def take(count):
        nonlocal i
        assert i + count <= len(data), (source, i, count)
        value = data[i:i + count]
        i += count
        return value

    def zstring():
        nonlocal i
        end = data.index(0, i)
        value = data[i:end].decode('cp932', errors='strict')
        i = end + 1
        return value
    while i < len(data):
        start = i
        op = take(1)[0]
        record = {'source': source, 'offset': start, 'op': op}
        if op == 2:
            count = struct.unpack('<H', take(2))[0]
            assert 0 < count < 100, (source, start, count)
            record['choices'] = []
            for k in range(count):
                item_offset = i
                item_id = struct.unpack('<H', take(2))[0]
                text = zstring()
                header = take(3)
                assert header[0] == 1 and header[2] == 3, (source, start, header)
                target_op = take(1)[0]
                target = ''
                if target_op in STRING:
                    take(STRING[target_op])
                    target = zstring()
                elif target_op in GENERIC:
                    take(GENERIC[target_op])
                else:
                    raise ValueError(('choice target', source, start, target_op))
                record['choices'].append({'offset': item_offset, 'id': item_id, 'text': text, 'target_op': target_op, 'target': target})
        elif op in STRING or op in DOUBLE:
            width = STRING.get(op, DOUBLE.get(op))
            record['params'] = take(width).hex()
            record['strings'] = [zstring()]
            if op in DOUBLE:
                record['strings'].append(zstring())
        elif op in GENERIC:
            record['params'] = take(GENERIC[op]).hex()
        else:
            raise ValueError(('unknown opcode', source, hex(start), hex(op)))
        record['end'] = i
        records.append(record)
    assert i == len(data), source
    return records

def display_text(raw, message=False):
    if message:
        assert raw.endswith('%K%P') and raw.count('%K') == raw.count('%P') == 1, raw
        raw = raw[:-4]
    raw = RUBY.sub(lambda m: m.group(1), raw)
    raw = re.sub('\\\\n[ \\u3000]*', '', raw)
    assert not re.search('[{}%\\\\\\x00-\\x1f\\x7f]', raw), raw
    assert raw and (not any(('\ue000' <= ch <= '\uf8ff' or ch == '�' for ch in raw))), raw
    return raw

def extract(archive, output, work):
    data = archive.read_bytes()
    entries = arc_entries(data)
    parsed = {}
    for e in entries:
        decoded = advhd.decrypt(data[e['offset']:e['offset'] + e['size']])
        parsed[e['name']] = parse_script(decoded, e['name'] + '.WSC')
    visible_ops = {2, 65, 66}
    stories = []
    excluded = []
    for e in entries:
        name = e['name']
        visible = any((r['op'] in visible_ops for r in parsed[name]))
        if name[0].isdigit():
            stories.append(name)
        else:
            assert not visible, ('non-numeric script contains visible text', name)
            excluded.append(name)
    rows = []
    names = collections.Counter()
    commands = collections.Counter()
    calls = []
    ruby_count = 0
    soft_breaks = 0
    max_source_lines = 0
    max_line_chars = 0
    for name in sorted(stories):
        for r in parsed[name]:
            commands[r['op']] += 1
            if r['op'] in (65, 66):
                raw = r['strings'][-1]
                body = display_text(raw, message=True)
                speaker = display_text(r['strings'][0]) if r['op'] == 66 else ''
                if speaker:
                    names[speaker] += 1
                ruby_count += len(RUBY.findall(raw))
                soft_breaks += raw.count('\\n')
                source_lines = raw[:-4].split('\\n')
                max_source_lines = max(max_source_lines, len(source_lines))
                max_line_chars = max(max_line_chars, *(len(RUBY.sub(lambda m: m.group(1), line)) for line in source_lines))
                rows.append({'line': len(rows) + 1, 'kind': 'dialogue' if speaker else 'narration', 'text': speaker + body, 'speaker': speaker, 'raw': raw, 'source': r['source'], 'offset': r['offset'], 'end': r['end'], 'archive_offset': next((e['offset'] for e in entries if e['name'] == name)), 'op': r['op']})
            elif r['op'] == 2:
                for c in r['choices']:
                    rows.append({'line': len(rows) + 1, 'kind': 'choice', 'text': display_text(c['text']), 'raw': c['text'], 'source': r['source'], 'offset': c['offset'], 'command_offset': r['offset'], 'op': r['op']})
    for name, records in parsed.items():
        for r in records:
            if r['op'] == 7:
                calls.append((name, r['offset'], r['strings'][0]))
            elif r['op'] == 2:
                calls.extend(((name, r['offset'], c['target']) for c in r['choices'] if c['target_op'] == 7))
    missing_calls = [c for c in calls if c[2] not in parsed]
    assert not missing_calls, missing_calls
    kinds = collections.Counter((r['kind'] for r in rows))
    assert len(rows) == commands[65] + commands[66] + kinds['choice']
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join((r['text'] for r in rows)) + '\n')
    work.mkdir(parents=True, exist_ok=True)
    with (work / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    summary = {'title': 'Bloody Call', 'platform': 'PC-JP', 'archive': str(archive), 'archive_bytes': len(data), 'archive_sha256': hashlib.sha256(data).hexdigest(), 'script_count': len(entries), 'script_bytes': sum((e['size'] for e in entries)), 'story_scripts': len(stories), 'story_bytes': sum((e['size'] for e in entries if e['name'] in stories)), 'excluded_scripts': excluded, 'excluded_visible_records': 0, 'narration': kinds['narration'], 'dialogue': kinds['dialogue'], 'messages': kinds['narration'] + kinds['dialogue'], 'choice_groups': commands[2], 'choices': kinds['choice'], 'segments': kinds['narration'] + kinds['dialogue'], 'multi_segment_pages': 0, 'total_rows': len(rows), 'ruby': ruby_count, 'soft_breaks': soft_breaks, 'max_source_lines': max_source_lines, 'max_source_line_chars': max_line_chars, 'names': dict(names), 'commands': {hex(k): v for k, v in sorted(commands.items())}, 'direct_calls': len(calls), 'missing_calls': 0, 'decode_errors': 0, 'unconsumed_script_bytes': 0, 'scripts': [{'name': e['name'], 'size': e['size'], 'records': len(parsed[e['name']])} for e in entries], 'output': str(output), 'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}
    (work / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'scripts', 'commands', 'names', 'excluded_scripts'}}, ensure_ascii=False, indent=2))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=pathlib.Path)
    ap.add_argument('output', type=pathlib.Path)
    ap.add_argument('--work', required=True, type=pathlib.Path)
    args = ap.parse_args()
    extract(args.archive, args.output, args.work)
if __name__ == '__main__':
    main()
