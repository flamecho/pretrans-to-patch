# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""シノビヤキモチヨ ver2.0: SGB typed events, visible name sprites and message pages.

Verified against the bundled common.dll 1.12.9.3 reader and running game.
The fixed input has no in-message click waits. Two automatic line folds stay
within their existing three-line pages, so page text can use source line groups.
"""
from pathlib import Path
from collections import Counter, defaultdict, deque
import argparse, hashlib, json, re
from _lib.sgb import Archive, parse_archive
PACK_SHA256 = 'a18f46f87bbc4d69bd00bacef6c23edbe1e797e206743a818d654db53908bacc'
DEFAULT_NAME = 'うしの'
NARRATIVE_FILES = {f'map/Map_{i:03d}.sgr' for i in range(5)}
SYSTEM_SCRIPTS = {'e6caf9a1-aebb-44d6-acc1-f2d347bfa052', 'd780029e-9b89-49e3-a4eb-c717e7cbf3c2', 'c61ec5b2-c1b4-4da8-8103-7faef5979921', '7c2b2925-1d32-4ed2-839b-6c62c2d64c83'}
NAME_SLOTS = (2, 6, 7)
IF_OPS = {46, 47, 48, 49, 50, 84}

def decode(text):
    text = text.replace('\\h[000]', DEFAULT_NAME).replace('\r\n', '\n')
    text = re.sub('\\\\(?:c\\[[0-9A-Fa-f]{6}\\]|z\\[\\d+\\]|i)', '', text)
    if '\\' in text or '\r' in text or re.search('[\\x00-\\x09\\x0b-\\x1f\\ue000-\\uf8ff\\ufffd]', text):
        raise ValueError(f'Unresolved display syntax: {text!r}')
    return text

def speaker_states(script):
    """Follow both conditional paths and choice bodies; sprites are slot state."""
    commands = script['commands']
    stack, blocks, branches = ([], {}, {})
    for i, command in enumerate(commands):
        op = command['op']
        if op in IF_OPS or op == 30:
            stack.append({'start': i, 'else': None, 'branches': []})
        elif op == 71:
            stack[-1]['else'] = i
        elif op == 74:
            stack[-1]['branches'].append(i)
        elif op == 72:
            block = stack.pop()
            block['end'] = i
            blocks[block['start']] = block
            for j in block['branches']:
                branches[j] = block
            if block['else'] is not None:
                blocks[block['else']] = block
    if stack:
        raise ValueError('Unclosed source conditional')
    states = defaultdict(set)
    states[0].add(('', '', ''))
    queue = deque([0])
    while queue:
        i = queue.popleft()
        if i >= len(commands):
            continue
        command = commands[i]
        op = command['op']
        attrs = [a['v'] for a in command['attrs']]
        values = set(states[i])
        if op in (23, 25, 26) and attrs[0] in NAME_SLOTS:
            index = NAME_SLOTS.index(attrs[0])
            updated = set()
            for previous in values:
                value = list(previous)
                if op == 26:
                    if tuple(attrs[5:7]) != (480, 325):
                        raise ValueError('Unverified name position')
                    value[index] = decode(attrs[1])
                else:
                    value[index] = ''
                updated.add(tuple(value))
            values = updated
        if op in IF_OPS:
            block = blocks[i]
            successors = [i + 1, block['else'] + 1 if block['else'] is not None else block['end'] + 1]
        elif op == 71:
            successors = [blocks[i]['end'] + 1]
        elif op == 30:
            successors = [j + 1 for j in blocks[i]['branches']]
        elif op == 74:
            successors = [branches[i]['end'] + 1]
        elif op == 8:
            successors = []
        else:
            successors = [i + 1]
        for j in successors:
            new = values - states[j]
            if new:
                states[j].update(new)
                queue.append(j)
    speakers = {}
    for command in commands:
        if command['op'] not in (29, 43):
            continue
        choices = set()
        for state in states[command['index']]:
            active = [name for name in state if name]
            if len(active) > 1:
                raise ValueError(f"Multiple name sprites: {script['guid']}:{command['index']}")
            choices.add(active[0] if active else '')
        if len(choices) != 1:
            raise ValueError(f"Ambiguous or unreachable message: {script['guid']}:{command['index']}: {choices}")
        speakers[command['index']] = choices.pop()
    return speakers

def pages(text, speaker):
    lines = text.split('\n')
    opened = []
    pairs = {'「': '」', '『': '』', '（': '）', '(': ')'}
    for start in range(0, len(lines), 3):
        value = ''.join(lines[start:start + 3])
        continuation = bool(opened)
        for ch in value:
            if ch in pairs:
                opened.append(pairs[ch])
            elif opened and ch == opened[-1]:
                opened.pop()
        if not value.strip():
            continue
        if speaker:
            if continuation or value.lstrip().startswith(tuple(pairs)):
                value = speaker + value
            else:
                value = speaker + '「' + value + '」'
        yield (start // 3, value)

def extract(data):
    owners = defaultdict(list)
    for event in data['events']:
        for sheet in event['sheets']:
            owners[sheet['script']].append({'event': event['name'], 'sheet': sheet['name']})
    rows, sources, excluded, counts = ([], [], [], Counter())
    names = Counter()
    for script in data['scripts']:
        narrative = script['file'] in NARRATIVE_FILES and script['guid'] not in SYSTEM_SCRIPTS
        speakers = speaker_states(script) if narrative else {}
        for command in script['commands']:
            op, attrs = (command['op'], command['attrs'])
            if op not in (26, 29, 30, 43, 44):
                continue
            source = {'file': script['file'], 'script': script['guid'], 'command': command['index'], 'offset': command['offset'], 'owners': owners[script['guid']]}
            counts[f'total_{op}'] += 1
            if op == 26:
                if narrative:
                    value = [a['v'] for a in attrs]
                    assert value[0] in NAME_SLOTS and tuple(value[5:7]) == (480, 325)
                    counts['name_sprites'] += 1
                else:
                    counts['gallery_counters'] += 1
                continue
            if op == 30:
                size = attrs[0]['v']
                choices = attrs[1:1 + size]
                assert len(choices) == size and all((a['t'] == 3 for a in choices))
                counts['total_choice_items'] += size
                if not narrative:
                    counts['system_choice_groups'] += 1
                    counts['system_choice_items'] += size
                    excluded.append(dict(source, kind='choices', reason='name/save/replay/gallery/settings controls'))
                    continue
                counts['story_choice_groups'] += 1
                for index, attr in enumerate(choices):
                    value = decode(attr['v']).replace('\n', '')
                    assert value.strip()
                    rows.append(value)
                    sources.append(dict(source, kind='choice', choice=index))
                    counts['choice_rows'] += 1
                continue
            assert attrs[0]['t'] == 3
            raw = attrs[0]['v']
            if not raw.strip():
                counts[f'empty_{op}'] += 1
                excluded.append(dict(source, kind=op, reason='empty display; world setting uses an image'))
                continue
            if not narrative:
                counts[f'system_{op}'] += 1
                excluded.append(dict(source, kind=op, reason='name/save/replay/gallery/settings/staff/update UI'))
                continue
            text = decode(raw)
            counts['body_hero_macros'] += raw.count('\\h[000]')
            counts['body_style_controls'] += len(re.findall('\\\\(?:c\\[[^\\]]*\\]|z\\[\\d+\\]|i)', raw))
            counts[f'narrative_{op}'] += 1
            if op == 44:
                rows.append(text.replace('\n', ''))
                sources.append(dict(source, kind='narrative_prompt'))
                counts['prompt_rows'] += 1
                continue
            speaker = speakers[command['index']]
            if speaker:
                names[speaker] += 1
                counts['named_commands'] += 1
            for page, value in pages(text, speaker):
                rows.append(value)
                sources.append(dict(source, kind='message' if op == 29 else 'dialogue', page=page, speaker=speaker))
                counts[f'pages_{op}'] += 1
    counts['rows'] = len(rows)
    assert len(rows) == counts['pages_29'] + counts['pages_43'] + counts['choice_rows'] + counts['prompt_rows']
    for op in (29, 43, 44):
        assert counts[f'total_{op}'] == counts[f'narrative_{op}'] + counts[f'system_{op}'] + counts[f'empty_{op}']
    assert counts['total_30'] == counts['story_choice_groups'] + counts['system_choice_groups']
    assert counts['total_26'] == counts['name_sprites'] + counts['gallery_counters']
    return (rows, sources, excluded, dict(counts), dict(names))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--audit-dir', type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.pack.read_bytes()).hexdigest() != PACK_SHA256:
        raise ValueError('Unverified input: recheck schema, name sprites, scope and pagination')
    archive = Archive(args.pack)
    data = parse_archive(archive, event_direction=True, resource_versions=(7, 8, 9))
    assert len(data['files']) == 17 and len(data['scripts']) == 202 and (len(data['events']) == 89)
    assert sum(data['command_counts'].values()) == 6164 and len(archive.zip.infolist()) == 992
    assert [hero['name'] for hero in data['heroes']] == [DEFAULT_NAME]
    rows, sources, excluded, counts, names = extract(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(rows) + '\n')
    summary = {'pack_sha256': PACK_SHA256, 'layout': 'single', 'default_name': DEFAULT_NAME, 'members': 992, 'sgr': 17, 'maps': 9, 'events': 89, 'scripts': 202, 'commands': 6164, 'counts': counts, 'names': names, 'unresolved': 0}
    if args.audit_dir:
        args.audit_dir.mkdir(parents=True, exist_ok=True)
        (args.audit_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (args.audit_dir / 'sources.json').write_text(json.dumps({'rows': sources, 'excluded': excluded}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()
