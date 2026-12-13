# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified Qoo.Ks reader and default-name display rules for Manege Switch 1.0.4."""
import collections
import hashlib
import re
import struct
from pathlib import Path
TITLE_ID = '010037500DF38000'
VERSION = 262144
FIRST_NAME = 'エマ'
SOURCE_SHA256 = 'f20228e2decd26f4fdd9f2ef5bf7fab5d06128f6e579dedf4dcc492a838e9da9'
FORMAL = tuple((f'ch00_{i:02d}.ks' for i in range(1, 5))) + tuple((f'ch{route:02d}_{part}.ks' for route in range(1, 7) for part in ('01', '02', '03', '04', '05', 'ed01', 'ed02', 'sp'))) + ('ch99_01.ks', 'ch99_ed01.ks')
ATTR = re.compile('(\\w+)\\s*=\\s*(?:"([^"]*)"|\\x27([^\\x27]*)\\x27|([^\\s\\]]+))')
TAG = re.compile('^\\[(/?\\w+)(.*?)\\]$', re.S)

def require(condition, message):
    if not condition:
        raise ValueError(message)

def fingerprint(directory):
    digest = hashlib.sha256()
    paths = sorted(directory.glob('*'), key=lambda p: p.name.lower())
    for path in paths:
        if path.suffix.lower() in ('.ks', '.akb'):
            digest.update(path.name.lower().encode('ascii') + b'\x00')
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()

def parse(path):
    text = path.read_bytes().decode('cp932', errors='strict')
    lines = text.replace('\r\r\n', '\n').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    result, message = ([], None)
    for line_no, source in enumerate(lines, 1):
        active = source.split(';', 1)[0].strip(' \t')
        if not active:
            continue
        match = TAG.fullmatch(active.rstrip())
        location = f'{path.name}:{line_no}'
        if message is not None:
            if match and match[1].upper() == '/MESSAGE':
                message['text'] = ''.join(message.pop('parts'))
                message['end_line'] = line_no
                result.append(message)
                message = None
            else:
                if path.name in FORMAL:
                    require('[' not in active and ']' not in active, f'{location}: unsupported inline command')
                message['parts'].append(active)
            continue
        if active.startswith('*'):
            result.append({'kind': 'label', 'label': active.split()[0].lower(), 'line': line_no})
        elif match:
            kind = match[1].upper()
            require(not kind.startswith('/'), f'{location}: orphan closing command')
            attrs = {m[1].lower(): next((g for g in m.groups()[1:] if g is not None)) for m in ATTR.finditer(match[2])}
            event = {'kind': kind, 'attrs': attrs, 'line': line_no}
            if kind == 'MESSAGE':
                event['parts'] = []
                message = event
            else:
                result.append(event)
        else:
            raise ValueError(f'{location}: unclassified text')
    require(message is None, f'{path.name}: unterminated MESSAGE')
    return result

def read_index(directory):
    blob = (directory / 'kslist.akb').read_bytes()
    require(blob[:4] == b'AKB\x00', 'not an AKB script index')
    header = struct.unpack_from('<11I', blob)
    require(44 + header[1] * 8 + header[2] * 40 + header[3] * 16 == header[4], 'unexpected AKB table layout')
    result = {}
    for index in range(header[2]):
        entry = struct.unpack_from('<10I', blob, 44 + header[1] * 8 + index * 40)
        start = header[4] + entry[1]
        name = blob[start:blob.index(b'\x00', start)].decode('cp932') + '.ks'
        require(name not in result, f'duplicate AKB file {name}')
        result[name] = {'tags': entry[5], 'messages': entry[8], 'labels': entry[4]}
    return result

def extract(directory):
    directory = Path(directory)
    require(fingerprint(directory) == SOURCE_SHA256, 'source differs from verified Switch 1.0.4 external KS; run manege_unpack.py')
    indexed = read_index(directory)
    scripts = {p.name: parse(p) for p in directory.glob('*.ks')}
    require(len(indexed) == 75 and set(indexed) == set(scripts), 'script/index coverage differs')
    require(set(FORMAL).issubset(indexed), 'missing formal story script')
    labels = {name: {e['label']: i for i, e in enumerate(events) if e['kind'] == 'label'} for name, events in scripts.items()}
    records, excluded = ([], [])
    stats, file_stats = (collections.Counter(), {})
    for name in indexed:
        events = scripts[name]
        source_messages = sum((e['kind'] == 'MESSAGE' for e in events))
        if name not in FORMAL:
            stats['excluded_test_messages'] += source_messages
            stats['excluded_test_choices'] += sum((e['kind'] == 'SELECT' for e in events))
            continue
        require(source_messages == indexed[name]['messages'], f'{name}: AKB message count differs')
        require(len(labels[name]) == sum((e['kind'] == 'label' for e in events)), f'{name}: duplicate label')
        reject = set()
        for i, event in enumerate(events):
            attrs = event.get('attrs', {})
            kind = event['kind']
            if kind in ('CALL', 'NEXT', 'IF_PARAM_NEXT', 'IF_PARAM_CALL', 'IF_READED_NEXT', 'IF_SYS_READED_NEXT'):
                for key, target_key in (('file', 'target'), ('comp', 'comptarget'), ('incomp', 'incomptarget')):
                    if key in attrs:
                        target_file = attrs[key].lower()
                        require(target_file in scripts, f"{name}:{event['line']}: missing script")
                        require(attrs[target_key].lower() in labels[target_file], f"{name}:{event['line']}: missing target label")
            if kind == 'IF_PARAM_NEXT' and attrs.get('value') == 'firstname':
                require(attrs.get('param') == FIRST_NAME and 'comp' not in attrs and (attrs['incomp'].lower() == name), f'{name}: unexpected name condition')
                begin = labels[name][attrs['incomptarget'].lower()]
                jump = events[begin - 1]
                require(jump['kind'] == 'NEXT' and jump['attrs']['file'].lower() == name, f'{name}: unexpected rename branch boundary')
                end = labels[name][jump['attrs']['target'].lower()]
                require(i < begin < end, f'{name}: invalid rename branch interval')
                reject.update(range(begin, end))
                stats['default_name_branches'] += 1
        window, per_file = ('normal', collections.Counter())
        for i, event in enumerate(events):
            kind, attrs = (event['kind'], event.get('attrs', {}))
            if i in reject:
                if kind == 'MESSAGE':
                    excluded.append({'source': name, 'line': event['line'], 'reason': 'custom_name_branch', 'text': event['text']})
                    stats['custom_name_messages'] += 1
                    per_file['custom_name_messages'] += 1
                continue
            if kind == 'CHANGEMSG':
                window = attrs['param'].lower()
                require(window in ('normal', 'fullscreen'), f'{name}: unknown message window')
            elif kind == 'MESSAGE':
                raw = event['text']
                require(bool(raw), f"{name}:{event['line']}: empty MESSAGE")
                stats['name_macros'] += raw.count('＄エマ')
                text = raw.replace('＄エマ', FIRST_NAME)
                nameplate = attrs.get('name', '').replace('主人公', FIRST_NAME)
                if window == 'normal' and nameplate:
                    text = nameplate + text
                    stats['named_messages'] += 1
                records.append({'kind': 'message', 'source': name, 'line': event['line'], 'end_line': event['end_line'], 'window': window, 'style': attrs.get('window', 'normal'), 'name': nameplate, 'raw': raw, 'text': text, 'voice': attrs.get('voice', '')})
                per_file['messages'] += 1
                stats[window + '_messages'] += 1
            elif kind == 'SELECT':
                word = attrs.get('word', '')
                require(bool(word) and '[' not in word, f'{name}: unsupported choice')
                records.append({'kind': 'choice', 'source': name, 'line': event['line'], 'text': word})
                per_file['choices'] += 1
        file_stats[name] = dict(per_file, source_messages=source_messages)
    stats['messages'] = sum((r['kind'] == 'message' for r in records))
    stats['choices'] = sum((r['kind'] == 'choice' for r in records))
    stats['formal_source_messages'] = sum((s['source_messages'] for s in file_stats.values()))
    stats['rows'] = len(records)
    stats['formal_scripts'] = len(file_stats)
    expected = {'default_name_branches': 562, 'custom_name_messages': 562, 'formal_source_messages': 26439, 'messages': 25877, 'choices': 139, 'normal_messages': 25259, 'fullscreen_messages': 618, 'rows': 26016}
    require(all((stats[key] == value for key, value in expected.items())), 'coverage differs from verified build')
    return (records, excluded, dict(stats), file_stats)
