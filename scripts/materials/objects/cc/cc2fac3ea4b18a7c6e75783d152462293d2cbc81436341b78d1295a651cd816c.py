"""Extract all three Katakoi Contrast Switch volumes with default names and pages."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import hashlib
import json
import re
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path
SKILL_SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_SCRIPTS))
import tlicolity_extract as tat
DEFAULT_NAME = '冴子'
BROKEN_COMMANDS = {'vol1/1_1/EV001_015.tat': {69}, 'vol1/1_1/EV001_030.tat': {409}, 'vol1/1_2/EV002_005.tat': {29}, 'vol1/1_2/EV002_008.tat': {69}, 'vol1/1_2/EV002_014.tat': {555}, 'vol1/1_2/EV002_019.tat': {234}, 'vol1/1_2/EV002_026.tat': {137}, 'vol1/1_3/EV003_017.tat': {709}, 'vol2/2_3/EV130_012.tat': {107}}
STRAY_DELIMITERS = {'vol1/1_1/EV001_019.tat': {321: ('<<Chara', '<Chara')}, 'vol1/1_1/EV001_023.tat': {77: ('<<KW>', '<KW>')}, 'vol1/1_4/ED01.tat': {109: ('/---', '//---')}, 'vol2/2_3/EV130_004.tat': {462: ('>]', '>')}, 'vol3/3_0/EV200_006.tat': {308: ('>]', '>')}, 'vol3/3_1/EV210_021.tat': {210: ('>]', '>')}, 'vol3/3_1/EV210_029.tat': {289: ('>]', '>'), 561: ('>]', '>')}}

def archive(index, body):
    d = index.read_bytes()
    data = body.read_bytes()
    assert d[:4] == b'RSON' and struct.unpack_from('<I', d, 4)[0] == len(d)
    entries = []
    pos = 18
    while d[pos] == 0:
        pos += 1
    while d[pos:pos + 2] == b'\xc8\x02':
        kind = d[pos + 2]
        assert kind in (32, 48)
        fmt = '<II' if kind == 32 else '<HH'
        entries.append(struct.unpack_from(fmt, d, pos + 3))
        pos += 3 + struct.calcsize(fmt)
        while d[pos] == 0:
            pos += 1
    names = []
    for match in re.finditer(b'\x88', d[pos:]):
        p = pos + match.start()
        length = d[p + 1]
        try:
            name = d[p + 2:p + 2 + length].decode('utf-16-le')
        except UnicodeError:
            continue
        if name.startswith('/'):
            names.append(name.lstrip('/'))
    assert len(entries) == len(names) == len(set(names)), (len(entries), len(names))
    spans = sorted(((o, o + s) for o, s in entries))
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

def expand(text):
    text = re.sub('\\\\r?\\\\n[ \\u3000]?', '', text)
    text = re.sub('\\\\n[ \\u3000]?', '', text)
    text = text.replace('${FirstName}', DEFAULT_NAME)
    if '${' in text or '#' in text or '｛' in text or ('｝' in text):
        raise ValueError(f'unresolved text syntax: {text!r}')
    return text

def parse(text, source, rows, mapping, stats, pages):
    lines = text.splitlines()
    for number, (old, new) in STRAY_DELIMITERS.get(source, {}).items():
        line = lines[number - 1]
        assert line.count(old) == 1
        lines[number - 1] = line.replace(old, new)
        mapping.append({'source': source, 'source_line': number, 'kind': 'source_stray_delimiter', 'raw': line})
        stats['source_stray_delimiters'] += 1
    for number in BROKEN_COMMANDS.get(source, set()):
        line = lines[number - 1]
        assert line.count('<') == line.count('>') + 1
        assert re.search('<(?:Update Cross,\\d+|Chara(?:Delete)? .+)$', line)
        lines[number - 1] += '>'
        mapping.append({'source': source, 'source_line': number, 'kind': 'source_missing_command_end', 'raw': line})
        stats['source_missing_command_end'] += 1
    parse_tokens(tat.tokens('\n'.join(lines)), source, rows, mapping, stats, pages)

def parse_tokens(ts, source, rows, mapping, stats, page_map):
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
    names_in_segment = []

    def finish_segment(line):
        nonlocal buf, name, variant, first_line, names_in_segment
        value = ''.join(buf).strip(' \t\u3000')
        if value:
            value = expand(value)
            rows.append(value)
            page.append(len(rows))
            mapping.append({'line': len(rows), 'source': source, 'source_line': first_line or line, 'kind': 'segment', 'names': names_in_segment})
            stats['segments'] += 1
            stats['named_segments'] += bool(names_in_segment)
        buf = []
        name = ''
        variant = 0
        first_line = None
        names_in_segment = []

    def finish_page(line):
        finish_segment(line)
        if len(page) > 1:
            rows.append(''.join((rows[i - 1] for i in page)))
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
                    stats['name_changes_with_pending_text'] += 1
                name = value
        elif kind == 'text':
            if variant != 2:
                part = value.lstrip(' \t\u3000') if line_start else value
                if part:
                    if name:
                        prefix = expand(name).strip(' \t\u3000')
                        if prefix and (not part.startswith(prefix)):
                            buf.append(prefix)
                        names_in_segment.append(prefix)
                        name = ''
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
                match = re.fullmatch('([^,]+),\\s*\\(SYSTEMSTR_PlayerFirstName\\s*(!=|==)\\s*([^()]+)\\)', args)
                if not match:
                    raise ValueError(f'unknown name condition: {source}:{line}: {args}')
                target, op, default = match.groups()
                yes = DEFAULT_NAME != default.strip() if op == '!=' else DEFAULT_NAME == default.strip()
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
            elif command in ('TitleReturn', 'Return', 'Jump', 'JumpR', 'JumpFileR', 'GameMode'):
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
        listed = set(re.findall('"([^"\\n]+\\.tat)"', files['filelist.json'].decode('utf-8-sig')))
        actual = {n for n in files if n.endswith('.tat')}
        assert actual <= listed
        included = sorted((n for n in actual if re.match('^\\d', n)))
        stats = Counter()
        begin = len(rows)
        per_file = {}
        for path in included:
            source = f'vol{vol}/' + path
            text = files[path].decode('utf-8-sig')
            start = len(rows)
            parse(text, source, rows, mapping, stats, pages)
            per_file[path] = [rows[x['line'] - 1] for x in mapping if x.get('source') == source and x.get('kind') == 'segment']
            stats['raw_waits'] += len(re.findall('<KW(?:NC)?>', tat.strip_comments(text)))
            assert len(rows) > start
        misc = {n: files[n].decode('utf-8-sig') for n in actual - set(included)}
        assert set(misc) == {'common.tat', 'scene_lock_back.tat', 'event_lock_back.tat', 'start.tat'}
        for name in ('common.tat', 'event_lock_back.tat', 'start.tat'):
            ts = tat.tokens(misc[name])
            assert not any((k == 'text' and v.strip() for k, v, l in ts)), name
            assert not any((k == 'cmd' and v.startswith(('SltAdd ', 'SltRun')) for k, v, l in ts)), name
        replay_rows = []
        replay_mapping = []
        replay_stats = Counter()
        replay_pages = []
        parse(misc['scene_lock_back.tat'], f'vol{vol}/scene_lock_back.tat', replay_rows, replay_mapping, replay_stats, replay_pages)
        replay_segments = [replay_rows[x['line'] - 1] for x in replay_mapping if x.get('kind') == 'segment']
        matches = []
        for segment in replay_segments:
            found = [name for name, values in per_file.items() if segment in values]
            if not found:
                raise ValueError(f'unique replay text in volume {vol}: {segment}')
            matches.append(found)
        for name, text in misc.items():
            for target in re.findall('([\\w/]+\\.tat)', tat.strip_comments(text)):
                assert target in actual, (name, target)
        volumes.append({'volume': vol, 'archive_members': len(files), 'body_bytes': (base / 'script.membody').stat().st_size, 'tat_files': len(actual), 'story_files': len(included), 'rows': len(rows) - begin, 'missing_filelist_entries': sorted(listed - actual), 'excluded': sorted(misc), 'replay_duplicate_segments': len(replay_segments), 'stats': dict(stats)})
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
        print('volume', v['volume'], 'stories', v['story_files'], 'rows', v['rows'], 'replay copies', v['replay_duplicate_segments'], 'stats', {k: n for k, n in v['stats'].items() if not k.startswith('command_')})
