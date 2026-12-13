# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract all three Tlicolity Eyes Switch volumes from RSON/RZ TAT archives."""
import argparse
import hashlib
import json
import re
import struct
import zlib
from collections import Counter
from pathlib import Path
NAMES = {1: '桜', 2: '棗', 3: '葵'}

def archive(index, body):
    d = index.read_bytes()
    data = body.read_bytes()
    assert d[:4] == b'RSON' and struct.unpack_from('<I', d, 4)[0] == len(d)
    entries = []
    pos = 21
    while d[pos:pos + 2] == b'\xc8\x02':
        kind = d[pos + 2]
        assert kind in (32, 48)
        fmt = '<II' if kind == 32 else '<HH'
        off, size = struct.unpack_from(fmt, d, pos + 3)
        entries.append((off, size))
        pos += 3 + struct.calcsize(fmt)
        if d[pos] == 0:
            pos += 1
        else:
            break
    names = []
    for m in re.finditer(b'\x88', d[pos:]):
        p = pos + m.start()
        length = d[p + 1]
        try:
            s = d[p + 2:p + 2 + length].decode('utf-16-le')
        except UnicodeError:
            continue
        if s.startswith('/'):
            names.append(s.lstrip('/'))
    assert len(entries) == len(names) and len(set(names)) == len(names)
    spans = sorted(((off, off + size) for off, size in entries))
    assert spans[0][0] == 0 and spans[-1][1] == len(data)
    assert all((a[1] == b[0] for a, b in zip(spans, spans[1:])))
    result = {}
    for name, (off, size) in zip(names, entries):
        raw = data[off:off + size]
        if raw[:2] == b'RZ':
            z = zlib.decompressobj()
            raw = z.decompress(raw[6:]) + z.flush()
            assert z.eof and (not z.unused_data) and (not z.unconsumed_tail)
        result[name] = raw
    return result

def strip_comments(text):
    text = re.sub('//[^\\n]*', '', text)
    text = re.sub('/\\*.*?\\*/', lambda m: '\n' * m.group().count('\n'), text, flags=re.S)
    return text

def tokens(text):
    """Read commands at top-level >, preserving comparisons inside parentheses."""
    text = strip_comments(text)
    result = []
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.strip() in {'[', ']', '>'}:
            result.append(('malformed_syntax', line.strip(), line_no))
            continue
        if re.fullmatch('\\s*\\[[^\\]]+\\]\\s*', line):
            result.append(('label', line.strip()[1:-1], line_no))
            continue
        pos = 0
        start = 0
        if line.startswith(']<'):
            result.append(('malformed_syntax', ']', line_no))
            pos = start = 1
        while pos < len(line):
            kind = None
            end = None
            if line[pos] == '<' and pos + 1 < len(line) and line[pos + 1].isalpha():
                depth = 0
                quote = None
                end = pos + 1
                while end < len(line):
                    c = line[end]
                    if quote:
                        if c == quote:
                            quote = None
                    elif c in '"\'':
                        quote = c
                    elif c == '(':
                        depth += 1
                    elif c == ')':
                        depth -= 1
                    elif c == '>' and depth <= 0:
                        break
                    end += 1
                if end == len(line):
                    if pos == 0 and re.match('^<(Chara |CharaDelete |JumpR )', line) or re.fullmatch('<WinClear(?: ON)?', line[pos:]) or (pos == 0 and re.fullmatch('<If .+>\\)', line)):
                        kind = 'malformed_cmd'
                        payload = line[pos + 1:]
                    else:
                        raise ValueError(f'unterminated command at line {line_no}: {line}')
                else:
                    kind = 'cmd'
                    payload = line[pos + 1:end]
                    end += 1
            elif line[pos] == '｛':
                close = line.find('｝', pos)
                if close < 0:
                    raise ValueError(f'unterminated nameplate at {line_no}')
                kind = 'name'
                payload = line[pos + 1:close]
                end = close + 1
            elif line[pos:pos + 2] == '#T' and pos + 2 < len(line) and line[pos + 2].isdigit():
                kind = 'variant'
                payload = line[pos + 2]
                end = pos + 3
            elif line[pos] == '>' and line[pos + 1:].startswith('<KW'):
                kind = 'malformed_syntax'
                payload = '>'
                end = pos + 1
            if kind:
                if start < pos:
                    result.append(('text', line[start:pos], line_no))
                result.append((kind, payload, line_no))
                pos = end
                start = pos
            else:
                pos += 1
        if start < len(line):
            result.append(('text', line[start:], line_no))
        result.append(('newline', '', line_no))
    return result

def expand(text):
    text = re.sub('\\\\r?\\\\n[ \\u3000]?', '', text)
    text = re.sub('\\\\n[ \\u3000]?', '', text)
    for vol, name in NAMES.items():
        text = text.replace('${Vol%d_FirstName}' % vol, name)
    if '${' in text or '#' in text or '｛' in text or ('｝' in text):
        raise ValueError(f'unresolved text syntax: {text!r}')
    return text

def parse(text, source, rows, mapping, stats, page_map):
    ts = tokens(text)
    labels = {v: i for i, (k, v, l) in enumerate(ts) if k == 'label'}
    buf = []
    page = []
    name = ''
    variant = 0
    pending = []
    name_branch_end = []
    pos = 0
    line_start = True
    first_line = None

    def finish_segment(line):
        nonlocal buf, name, variant, first_line
        value = ''.join(buf).strip(' \t\u3000')
        if value:
            value = expand(value)
            prefix = expand(name).strip(' \t\u3000') if name else ''
            if prefix and (not value.startswith(prefix)):
                value = prefix + value
            rows.append(value)
            page.append(len(rows))
            mapping.append({'line': len(rows), 'source': source, 'source_line': first_line or line, 'kind': 'segment', 'name': prefix})
            stats['segments'] += 1
            stats['named_segments'] += bool(prefix)
        buf = []
        name = ''
        variant = 0
        first_line = None

    def finish_page(line):
        finish_segment(line)
        if len(page) > 1:
            value = ''.join((rows[i - 1] for i in page))
            rows.append(value)
            page_map.append({'segments': page.copy(), 'merged': len(rows), 'source': source + ':' + str(line)})
            mapping.append({'line': len(rows), 'source': source, 'source_line': line, 'kind': 'merged'})
            stats['multi_segment_pages'] += 1
        if page:
            stats['pages'] += 1
        page.clear()
    while pos < len(ts):
        kind, value, line = ts[pos]
        if kind == 'newline':
            line_start = True
        elif kind == 'malformed_syntax':
            stats['source_stray_delimiters'] += 1
            mapping.append({'source': source, 'source_line': line, 'kind': 'source_stray_delimiter', 'raw': value})
        elif kind == 'variant':
            variant = int(value)
            stats['variant_' + value] += 1
        elif kind == 'name':
            if variant != 2:
                if ''.join(buf).strip():
                    raise ValueError(f'nameplate inside segment at {source}:{line}')
                name = value
        elif kind == 'text':
            if variant != 2:
                part = value.lstrip(' \t\u3000') if line_start else value
                if part:
                    buf.append(part)
                    first_line = first_line or line
            elif value.strip():
                stats['excluded_variant_runs'] += 1
            line_start = False
        elif kind in ('cmd', 'malformed_cmd'):
            if kind == 'malformed_cmd':
                stats['source_malformed_commands'] += 1
                mapping.append({'source': source, 'source_line': line, 'kind': 'source_malformed_command', 'raw': value})
            command, _, args = value.strip().partition(' ')
            args = args.strip()
            stats['command_' + command] += 1
            if command == 'If' and 'PlayerFirstName' in args:
                match = re.fullmatch('([^,]+),\\s*\\(SYSTEMSTR_(?:VOL([123])_)?PlayerFirstName\\s*(!=|==)\\s*([^()]+)\\)', args)
                if not match:
                    raise ValueError(f'unknown name condition: {source}:{line}: {args}')
                target, vol, op, default = match.groups()
                vol = int(vol or source[3])
                yes = NAMES[vol] != default.strip() if op == '!=' else NAMES[vol] == default.strip()
                if yes:
                    pos = labels[target]
                    continue
                endif = next((ts[j][1].strip().partition(' ')[2].strip() for j in range(pos + 1, labels[target]) if ts[j][0] == 'cmd' and ts[j][1].startswith('Jump ')), None)
                if not endif or endif not in labels:
                    raise ValueError('name branch has no join label')
                name_branch_end.append(endif)
                stats['default_name_branches'] += 1
            elif command == 'Jump' and name_branch_end and (args == name_branch_end[-1]):
                pos = labels[args]
                name_branch_end.pop()
                continue
            elif command in ('KW', 'KWNC'):
                stats['clicks'] += 1
                finish_segment(line)
            elif command == 'WinClear':
                finish_page(line)
            elif command == 'SltDel':
                pending = []
            elif command == 'SltAdd':
                fields = args.split(',', 2)
                if len(fields) != 3:
                    raise ValueError(f'unknown selection at {source}:{line}')
                pending.append((expand(fields[2].strip()), line))
            elif command == 'SltRun':
                finish_page(line)
                if not pending:
                    raise ValueError('empty selection group')
                for option, source_line in pending:
                    rows.append(option)
                    mapping.append({'line': len(rows), 'source': source, 'source_line': source_line, 'kind': 'option'})
                    stats['options'] += 1
                stats['selection_groups'] += 1
                pending = []
            elif command in ('TitleReturn', 'Return', 'Jump', 'JumpR', 'GameMode'):
                if ''.join(buf).strip() or page:
                    finish_page(line)
            elif command == 'LF':
                pass
        pos += 1
    finish_page(ts[-1][2] if ts else 1)
    assert not pending and (not name_branch_end)

def build(romfs, output, audit):
    rows = []
    mapping = []
    pages = []
    volumes = []
    for vol in range(1, 4):
        base = romfs / f'vol{vol}' / 'common'
        files = archive(base / 'script.memfs', base / 'script.membody')
        listed = set(re.findall('"([^"]+\\.tat)"', files['filelist.json'].decode('utf-8-sig')))
        actual = {n for n in files if n.endswith('.tat')}
        assert actual <= listed
        stats = Counter()
        begin = len(rows)
        included = sorted((n for n in actual if re.match('^\\d', n)))
        for path in included:
            source = f'vol{vol}/' + path
            parse(files[path].decode('utf-8-sig'), source, rows, mapping, stats, pages)
        misc = {n: files[n].decode('utf-8-sig') for n in actual - set(included)}
        assert set(misc) == {'common.tat', 'scene_lock_back.tat', 'start.tat'}
        if vol == 2:
            original = strip_comments(files['102_yosuke/102_01_001.tat'].decode('utf-8-sig'))
            replay = strip_comments(misc['scene_lock_back.tat'])
            for phrase in ['（望月さんはねぼけているだけだし、', 'きっと不本意だよね……）', '振りほどいた。']:
                assert phrase in original and phrase in replay
        volumes.append({'volume': vol, 'archive_members': len(files), 'tat_files': len(actual), 'story_files': len(included), 'missing_filelist_entries': sorted(listed - actual), 'excluded': sorted(misc), 'rows': len(rows) - begin, 'stats': dict(stats)})
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(rows) + '\n')
    audit.mkdir(parents=True, exist_ok=True)
    (audit / 'layout.json').write_text(json.dumps({'pages': pages}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
        for entry in mapping:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    summary = {'volumes': volumes, 'rows': len(rows), 'segments': sum((v['stats'].get('segments', 0) for v in volumes)), 'options': sum((v['stats'].get('options', 0) for v in volumes)), 'multi_segment_pages': len(pages), 'sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'unresolved': 0}
    assert len(rows) == summary['segments'] + summary['options'] + len(pages)
    (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'volumes'}, ensure_ascii=False))
    for v in volumes:
        print('volume', v['volume'], 'stories', v['story_files'], 'rows', v['rows'], 'stats', {k: n for k, n in v['stats'].items() if not k.startswith('command_')})
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('romfs', type=Path)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--audit', type=Path, required=True)
    a = p.parse_args()
    build(a.romfs, a.out, a.audit)
