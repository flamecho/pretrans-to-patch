# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Lovelydoll/Wildmachine-Memorial-: narrative pages and story choices."""
from pathlib import Path
from collections import Counter, defaultdict
import argparse
import hashlib
import json
from _lib.sgb import Archive, parse_archive
PACK_SHA256 = '4e6cbbc0dff2122d1d7aa8137b885d3c860658423fddc0a408232e2480676429'
DEFAULT_NAME = 'シルフィ'
SYSTEM_FILES = {'map/Map_015.sgr', 'map/Map_017.sgr'}
SYSTEM_SCRIPTS = {'1c92d6a7-62db-4a4c-b803-c6f6dc739fe3', 'defcfcb1-bf77-4677-ad6b-bfd1066d35d1', 'db23e9d1-41a5-42b3-8b41-de3c4feee6ec', 'beef5c37-8641-44da-96ba-d68369b20e9e', '9e85502d-2662-40c6-a5a7-3fc0ed1f10ef', '085f4f59-5626-4bb3-9e5d-caa2927a5376', '901d6403-8567-4226-883a-1b4cc732f199'}
STATE_CHOICES = {('892f41ce-6d76-4d3c-8664-7098e3d832d9', 29), ('e5168650-cc34-40ee-8301-13059642a240', 103), ('ae1eb977-8f81-49b6-b7d7-89c3d71c85e1', 213)}
SYSTEM_TELOPS = {('a099d838-8aae-423d-94b0-ed586743e536', 3), ('a099d838-8aae-423d-94b0-ed586743e536', 4), ('7ea2aefc-ba98-462e-a4c7-f24d53e30fee', 2)}

def display_lines(text, identity):
    text = text.replace('\\h[000]', DEFAULT_NAME).replace('\r\n', '\n')
    if '\\' in text or '\r' in text:
        raise ValueError(f'Unresolved display control at {identity}: {text!r}')
    return text.split('\n')

def text_pages(text, identity):
    lines = display_lines(text, identity)
    return [(start // 3, ''.join(lines[start:start + 3])) for start in range(0, len(lines), 3) if ''.join(lines[start:start + 3]).strip()]

def extract(data):
    owners = defaultdict(list)
    for event in data['events']:
        for sheet in event['sheets']:
            owners[sheet['script']].append({'event': event['name'], 'sheet': sheet['name']})
    rows, sources, exclusions, counts = ([], [], [], Counter())
    for script in data['scripts']:
        system = script['file'] in SYSTEM_FILES or script['guid'] in SYSTEM_SCRIPTS
        for command in script['commands']:
            op, attrs = (command['op'], command['attrs'])
            if op not in (29, 30, 43, 44):
                continue
            identity = (script['guid'], command['index'])
            source = {'file': script['file'], 'script': script['guid'], 'command': command['index'], 'offset': command['offset'], 'owners': owners[script['guid']]}
            if op == 30:
                size = attrs[0]['v']
                choices = attrs[1:1 + size]
                assert len(choices) == size and all((a['t'] == 3 for a in choices))
                if system or identity in STATE_CHOICES:
                    counts['system_choice_groups'] += 1
                    counts['system_choices'] += size
                    exclusions.append(dict(source, kind='choice', reason='replay/settings controls'))
                    continue
                counts['story_choice_groups'] += 1
                counts['story_choices'] += size
                for index, attr in enumerate(choices):
                    value = ''.join(display_lines(attr['v'], identity))
                    assert value.strip()
                    rows.append(value)
                    sources.append(dict(source, kind='choice', choice=index))
                continue
            assert attrs[0]['t'] == 3
            text = attrs[0]['v']
            kind = 'telop' if op == 44 else 'dialogue' if op == 43 else 'message'
            if not text.strip():
                counts[f'empty_{kind}s'] += 1
                exclusions.append(dict(source, kind=kind, reason='empty text'))
                continue
            if system or (op == 44 and identity in SYSTEM_TELOPS):
                counts[f'system_{kind}s'] += 1
                exclusions.append(dict(source, kind=kind, reason='system UI/staff roll'))
                continue
            counts['hero_macros'] += text.count('\\h[000]')
            counts[f'narrative_{kind}s'] += 1
            if op == 44:
                rows.append(''.join(display_lines(text, identity)))
                sources.append(dict(source, kind=kind))
                counts['telop_rows'] += 1
            else:
                for page, value in text_pages(text, identity):
                    rows.append(value)
                    sources.append(dict(source, kind=kind, page=page))
                    counts[f'{kind}_pages'] += 1
    counts['rows'] = len(rows)
    assert len(rows) == counts['message_pages'] + counts['dialogue_pages'] + counts['story_choices'] + counts['telop_rows']
    return (rows, sources, exclusions, dict(counts))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--summary', type=Path)
    parser.add_argument('--sources', type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.pack.read_bytes()).hexdigest() != PACK_SHA256:
        raise ValueError('Unverified build; recheck schema, scope and pagination')
    archive = Archive(args.pack)
    data = parse_archive(archive, event_direction=False, resource_versions=(7, 8, 9))
    assert len(data['scripts']) == 669 and sum(data['command_counts'].values()) == 12841
    assert len(data['events']) == 289 and len(data['files']) == 30
    rows, sources, exclusions, counts = extract(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(rows) + '\n')
    summary = {'pack_sha256': PACK_SHA256, 'name': DEFAULT_NAME, 'layout': 'single', 'archive_members': len(archive.zip.infolist()), 'sgr_files': len(data['files']), 'scripts': len(data['scripts']), 'events': len(data['events']), 'maps': len(data['maps']), 'commands': sum(data['command_counts'].values()), 'command_counts': data['command_counts'], 'counts': counts}
    for path, value in ((args.summary, summary), (args.sources, {'rows': sources, 'excluded': exclusions})):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()
