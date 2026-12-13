# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract displayed Japanese messages and text choices from QuinRose PSV KS archives."""
import argparse
from collections import Counter
from pathlib import Path
import re
from qpk import QPK
EVENTS = re.compile('\\[message\\b([^\\]]*)\\](.*?)\\[/message\\]|\\[select\\b([^\\]]*)\\]', re.I | re.S)
ATTR = re.compile('\\b([a-z]+)="([^"]*)"', re.I)
TAG = re.compile('\\[(/?[a-z]+)\\b([^\\]]*)\\]', re.I)

def visible(text, names):

    def expand(match):
        tag, arg = match.groups()
        if tag in {'f', '/f', 'br'}:
            return ''
        if tag == 'print':
            return names[dict(ATTR.findall(arg))['value']]
        raise ValueError(f'Unaudited inline tag: {tag}')
    return TAG.sub(expand, ''.join((line.strip() for line in text.splitlines()))).strip()

def extract(root, output, names):
    archive = QPK(root / 'KS.QPI', root / 'KS.QPK')
    counts = Counter()
    scripts = []
    for entry in archive.entries:
        data = archive.extract(entry)
        if entry['packed'] and len(data) != entry['unpacked']:
            raise ValueError(f"Wrong decompressed length at {entry['off']:#x}")
        if data.startswith(b'AKB\x00'):
            counts['akb'] += 1
            continue
        text = data.rstrip(b'\x00').decode('cp932')
        lines = text.splitlines()
        name = lines[0].lstrip('; ').strip()
        if name.startswith('開発用テスト'):
            counts['debug_scripts'] += 1
            continue
        script = '\n'.join((line for line in lines if not line.lstrip().startswith(';')))
        scripts.append((name, script))
    titles = {'prologue.ks': 0, 'op01.ks': 1, 'op02.ks': 2, 'op02_2.ks': 3}
    scripts.sort(key=lambda item: titles.get(item[0].lower(), 4))
    rows = []
    for name, script in scripts:
        counts['scripts'] += 1
        matches = list(EVENTS.finditer(script))
        if sum((m[1] is not None for m in matches)) != len(re.findall('\\[message\\b', script, re.I)):
            raise ValueError(f'Unpaired message in {name}')
        for match in matches:
            if match[3] is not None:
                attrs = dict(ATTR.findall(match[3]))
                if 'word' not in attrs:
                    counts['image_choices'] += 1
                    continue
                choice = visible(attrs['word'], names)
                if choice:
                    rows.append(choice)
                    counts['choices'] += 1
                else:
                    counts['empty_choices'] += 1
                continue
            attrs = dict(ATTR.findall(match[1]))
            window = attrs['window']
            if window == 'test':
                counts['debug'] += 1
                continue
            text = visible(match[2], names)
            if not text:
                counts['empty_messages'] += 1
                continue
            if window == 'kyara':
                speaker = visible(attrs.get('name', ''), names)
            elif window in {'heroine', 'monologue'}:
                speaker = names['firstname']
            elif window == 'togaki':
                speaker = ''
            else:
                raise ValueError(f'Unknown display window {window!r} in {name}')
            if not speaker:
                rows.append(text)
            elif window == 'monologue' or (text.startswith('「') and text.endswith('」')):
                rows.append(f'{speaker}{text}')
            else:
                rows.append(f'{speaker}「{text}」')
            counts['messages'] += 1
    if any((not row or '\x00' in row or '\r' in row or ('\n' in row) for row in rows)):
        raise ValueError('Invalid output row')
    output.write_text('\n'.join(rows) + '\n', encoding='utf-8-sig', newline='\n')
    return counts
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--firstname', required=True)
    parser.add_argument('--familyname', default='')
    args = parser.parse_args()
    print(dict(extract(args.data, args.output, {'firstname': args.firstname, 'familyname': args.familyname})))
