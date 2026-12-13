# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract verified Princess Closet Japanese NAM/MES/NAR Lua command resources."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
TITLE_ID = 72155451029069824
SCRIPT_HASH = '3f33f98da7826822ef1d8b88e4a2840bfe26de1bfb87f86ecbe64706381185a2'
MAIN_HASH = '15444e48bbbfa4d72934bf4bd859958130b67fdea8930b4a5350455306b41483'
ROUTES = ['prologue', 'leo', 'shu', 'kai', 'akito']
EXPECTED = {'prologue': 14, 'leo': 433, 'shu': 467, 'kai': 454, 'akito': 421}
MACROS = {'$FIRSTNAME': 'ほのか', '$LASTNAME': '志乃多', '$OWNER': '志乃多\u3000ほのか'}
OPS = {'SOU', 'BKG', 'BMV', 'SIN', 'FAC', 'POS', 'VIS', 'NAM', 'MES', 'KWA', 'NAR', 'EEN', 'CAV', 'CAH', 'EDS', 'GAV', 'GIT', 'STM', 'FWG', 'DIT', 'GCN', 'MOV', 'SFA', 'OWI', 'GST', 'PLA', 'EDF'}
PATH = re.compile('(\\w+)/main/(\\d+)/(\\d+)/pcloset_story_(\\d+)label(\\d+)\\.lua')

def inventory_hash(items):
    digest = hashlib.sha256()
    for name, raw in sorted(items):
        digest.update(name.encode('utf-8') + b'\x00' + hashlib.sha256(raw).digest())
    return digest.hexdigest()

def arguments(raw):
    """Read single-quoted arguments without treating punctuation as Lua code."""
    if not raw:
        return []
    result = []
    pos = 0
    while pos < len(raw):
        if raw[pos] != "'":
            raise ValueError('argument must start with a quote')
        pos += 1
        start = pos
        while pos < len(raw):
            if raw[pos] == '\\':
                pos += 2
            elif raw[pos] == "'":
                break
            else:
                pos += 1
        if pos >= len(raw):
            raise ValueError('unterminated argument')
        result.append(raw[start:pos])
        pos += 1
        if pos == len(raw):
            break
        if raw[pos] != ',':
            raise ValueError('unexpected argument separator')
        pos += 1
    return result

def visible(text):
    text = text.replace('\\n', '\n').replace("\\'", "'").replace('’', "'").replace('\\"', '"')
    for macro, value in MACROS.items():
        text = text.replace(macro, value)
    text = text.replace('\n', '')
    if any((ord(ch) < 32 for ch in text)) or '$' in text:
        raise ValueError('unresolved macro or display control')
    return text

def extract(resources, output, work):
    root = resources / 'Data' / 'StreamingAssets' / 'lua' / 'jp'
    items = [(p.relative_to(root).as_posix(), p.read_bytes()) for p in root.rglob('*.lua')]
    if inventory_hash(items) != SCRIPT_HASH:
        raise ValueError('unsupported Japanese scenario inventory')

    def sort_key(item):
        match = PATH.fullmatch(item[0])
        if not match or match[1] not in ROUTES:
            raise ValueError('unexpected scenario path')
        return (ROUTES.index(match[1]), *(int(match[i]) for i in range(2, 6)))
    rows = []
    mapping = []
    counts = Counter()
    route_counts = {r: Counter() for r in ROUTES}
    anomalies = []
    links = 0
    all_names = {n for n, _ in items}
    for name, raw in sorted(items, key=sort_key):
        text = raw.decode('utf-8-sig', 'strict')
        blocks = re.findall('local ([ab]) = \\[\\[(.*?)\\]\\]', text, re.S)
        if len(blocks) != 2:
            raise ValueError('unexpected Lua envelope')
        data = {k: json.loads(v) for k, v in blocks}
        if data['a']['shuffle_branch'] is not False:
            raise ValueError('unverified branch shuffling')
        route = name.split('/')[0]
        route_counts[route]['scripts'] += 1
        speaker = ''
        for index, command in enumerate(data['b']):
            match = re.fullmatch('([A-Z]+)\\((.*)\\);', command, re.S)
            if not match or match[1] not in OPS:
                raise ValueError(f'unknown command: {name}:{index}')
            op = match[1]
            args = arguments(match[2])
            counts[op] += 1
            if op == 'NAM':
                if len(args) != 1:
                    raise ValueError('invalid name parameters')
                speaker = visible('$OWNER' if args[0] == '$FIRSTNAME' else args[0])
            elif op in {'MES', 'NAR'}:
                if len(args) != 1 or not args[0]:
                    raise ValueError('invalid message parameters')
                body = visible(args[0])
                if op == 'MES' and (not speaker):
                    raise ValueError('message lacks a name source')
                result = (speaker if op == 'MES' else '') + body
                rows.append(result)
                mapping.append({'line': len(rows), 'source': name, 'command': index, 'op': op, 'name': speaker if op == 'MES' else '', 'text': body})
                route_counts[route][op] += 1
                if op == 'MES' and (not body.startswith(('「', '（', '『'))):
                    anomalies.append({'source': name, 'command': index, 'line': len(rows), 'text': body, 'name': speaker})
            elif op == 'EEN':
                if len(args) != 1:
                    raise ValueError('invalid continuation')
                if args[0] != 'NULL':
                    target = re.sub('label\\d+\\.lua$', args[0] + '.lua', name)
                    if target not in all_names:
                        raise ValueError(f'missing continuation: {name} -> {target}')
                    links += 1
        if not data['b'][-1].startswith('EEN('):
            raise ValueError('script lacks its continuation command')
    if {r: route_counts[r]['scripts'] for r in ROUTES} != EXPECTED:
        raise ValueError('scenario coverage mismatch')
    if (counts['MES'], counts['NAR'], counts['NAM'], counts['KWA']) != (26899, 7272, 26899, 34170):
        raise ValueError('command totals differ from verified build')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join(rows) + '\n')
    work.mkdir(parents=True, exist_ok=True)
    with (work / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
        for row in mapping:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    summary = {'title_id': f'{TITLE_ID:016X}', 'script_sha256': SCRIPT_HASH, 'scripts': len(items), 'commands': sum(counts.values()), 'opcodes': dict(counts), 'routes': route_counts, 'continuation_links': links, 'dialogue': counts['MES'], 'narration': counts['NAR'], 'segments': len(rows), 'multi_segment_pages': 0, 'choices': 0, 'extra_entries': 0, 'rows': len(rows), 'characters': sum(map(len, rows)), 'default_name': MACROS, 'anomalies': anomalies, 'unresolved': 0, 'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest()}
    (work / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'opcodes', 'anomalies'}}, ensure_ascii=False, indent=2))
    return summary
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--romfs', required=True, type=Path)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--work', required=True, type=Path)
    a = ap.parse_args()
    extract(a.romfs, a.out, a.work)
