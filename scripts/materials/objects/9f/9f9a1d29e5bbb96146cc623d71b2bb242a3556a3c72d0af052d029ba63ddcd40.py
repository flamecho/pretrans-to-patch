# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Bubblydoll Wildmachine ver.1.0: narrative text and story choices."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
from _lib.sgb import Archive, parse_archive
PACK_SHA256 = 'ddc5edd522e1d86b42f45e33d24a85483fc88eb5f9cac10620da4ce2c188868f'
DEFAULT_NAME = 'シルフィ'
SYSTEM_SCRIPTS = {'a48a2f0e-9554-4081-888f-b414841dc044', 'e39bfff8-d0d8-4780-91be-689b2ee1dc4a', 'd21073a4-100d-466c-8fee-03e2e6754db0', '4f507379-1819-4329-867a-21d3cebb366c', 'f15b3021-5e71-413b-a185-b92bb4edd4c2', '818f4403-9536-43db-b68d-deb48ca588ac', 'c7ac4245-9dd1-42cb-86ae-d1aa6a18fd46', '5612749e-a17c-4d08-936b-7b1baaf766a5', 'a8b8f61f-f01d-4444-a260-b986047f5787', 'b725715f-cf09-4888-9e00-d2b6217e92e5', '9e255516-8110-4cdb-9b31-291b85edcb7b', '0c3249f9-2d04-4e8a-b4a2-a7170cd74de5', 'd629c576-6142-47f8-820b-c54442158dd6', '74a76c46-9fd2-4af9-942a-bf6f04e6efef', '84592f94-59a4-41b7-beef-0860cb6b6de9'}
NARRATIVE_TELOPS = {('070bb530-dac1-4408-81e5-2a0023dde9f9', 9), ('070bb530-dac1-4408-81e5-2a0023dde9f9', 28), ('e01d21b7-c93f-4a58-8fc9-1f09ce624382', 3), ('1a62ab7a-7d23-405d-91ca-c9f9c63ce85e', 21), ('3b12e72f-7966-4a46-aca3-7b7cbd7080da', 8), ('3b12e72f-7966-4a46-aca3-7b7cbd7080da', 14), ('ab5efddc-63d4-4d0c-8715-b0e55383767d', 8), ('ab5efddc-63d4-4d0c-8715-b0e55383767d', 14), ('dc4dcacf-9ce8-43d6-a6b2-44729137c8d8', 8), ('dc4dcacf-9ce8-43d6-a6b2-44729137c8d8', 14)}

def text_pages(text, name):
    text = text.replace('\\h[000]', name).replace('\r\n', '\n').replace('\r', '')
    if '\\' in text:
        raise ValueError(f'Unresolved display control: {text!r}')
    display_lines = text.split('\n')
    pages = []
    for start in range(0, len(display_lines), 3):
        page = ''.join(display_lines[start:start + 3])
        if page.strip():
            pages.append(page)
    return pages

def extract(data, name):
    owners = {sheet['script']: event['name'] for event in data['events'] for sheet in event['sheets']}
    rows, sources, counts = ([], [], Counter())
    for script in data['scripts']:
        for command in script['commands']:
            op, attrs = (command['op'], command['attrs'])
            if op not in (29, 30, 44):
                continue
            identity = {'file': script['file'], 'script': script['guid'], 'event': owners.get(script['guid'], ''), 'command': command['index'], 'offset': command['offset']}
            if op == 29:
                text = attrs[0]['v']
                if not text:
                    counts['empty_messages'] += 1
                    continue
                if script['guid'] in SYSTEM_SCRIPTS:
                    counts['system_messages'] += 1
                    continue
                counts['narrative_messages'] += 1
                counts['hero_macros'] += text.count('\\h[000]')
                for page, value in enumerate(text_pages(text, name)):
                    rows.append(value)
                    sources.append(dict(identity, page=page, kind='message'))
                    counts['message_pages'] += 1
            elif op == 30:
                size = attrs[0]['v']
                choices = attrs[1:1 + size]
                assert all((a['t'] == 3 for a in choices))
                if script['guid'] in SYSTEM_SCRIPTS:
                    counts['system_choice_groups'] += 1
                    counts['system_choices'] += size
                    continue
                counts['story_choice_groups'] += 1
                counts['story_choices'] += size
                for choice, attr in enumerate(choices):
                    rows.append(attr['v'])
                    sources.append(dict(identity, choice=choice, kind='choice'))
            else:
                text = attrs[0]['v']
                if (script['guid'], command['index']) in NARRATIVE_TELOPS:
                    rows.append(text)
                    sources.append(dict(identity, kind='notification'))
                    counts['narrative_notifications'] += 1
                else:
                    counts['system_telops'] += 1
    counts['rows'] = len(rows)
    assert len(rows) == counts['message_pages'] + counts['story_choices'] + counts['narrative_notifications']
    return (rows, sources, dict(counts))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--name', default=DEFAULT_NAME)
    parser.add_argument('--summary', type=Path)
    parser.add_argument('--sources', type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.pack.read_bytes()).hexdigest() != PACK_SHA256:
        raise ValueError('Unverified pack build; recheck schema and display before extraction')
    if args.name != DEFAULT_NAME:
        raise ValueError('Only source-default name has verified display pagination')
    archive = Archive(args.pack)
    data = parse_archive(archive)
    assert len(data['scripts']) == 414 and sum(data['command_counts'].values()) == 6530
    rows, sources, counts = extract(data, args.name)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as output:
        output.write('\n'.join(rows) + '\n')
    summary = {'pack_sha256': PACK_SHA256, 'name': args.name, 'layout': 'single', 'archive_members': len(archive.zip.infolist()), 'sgr_files': len(data['files']), 'scripts': len(data['scripts']), 'events': len(data['events']), 'maps': len(data['maps']), 'commands': sum(data['command_counts'].values()), 'command_counts': data['command_counts'], 'counts': counts}
    for path, value in ((args.summary, summary), (args.sources, sources)):
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()
