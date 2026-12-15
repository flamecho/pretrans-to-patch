"""Audit ScrPlayer JSONL metadata without loading game resources or reading TXT."""
import argparse
from collections import Counter
import json
from pathlib import Path


def audit(rows):
    counts = Counter()
    names = set()
    identifiers = set()
    previous = -1
    for row in rows:
        kind = row['kind']
        code = bytes.fromhex(row['op_hex'])
        base = kind.removeprefix('boot_')
        prefix = {'message': b'\x5e\x14', 'choice': b'\x64\x0c', 'title': b'\x89\x08'}[base]
        if code[:2] != prefix or len(code) != prefix[1] or row['code'] <= previous:
            raise ValueError(f"Invalid instruction at {row['code']}")
        previous = row['code']
        counts[kind] += 1
        if kind in ('message', 'choice'):
            counts['lines'] += 1
            if row['line'] != counts['lines'] or len(row['display'].splitlines()) != 1:
                raise ValueError(f'Invalid reading line at {previous}')
        elif row['line'] is not None:
            raise ValueError(f'Unexpected system line at {previous}')
        if base == 'message':
            name, voice, body = row['fields']
            if code[2:4] in identifiers or not body.endswith('\n'):
                raise ValueError(f'Invalid message at {previous}')
            identifiers.add(code[2:4])
            if kind == 'message':
                if name:
                    names.add(name)
                    counts['named'] += 1
                elif voice:
                    counts['unnamed_voiced'] += 1
                counts['wraps'] += body.count('\n') - 1
                counts['escapes'] += body.count('\\')
    return dict(counts, names=len(names))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mapping', nargs='?', type=Path, help='ScrPlayer map.jsonl')
    parser.add_argument('--self-test', action='store_true', help='Check synthetic messages only')
    args = parser.parse_args()
    if args.self_test:
        first = dict(code=0, kind='message', op_hex='5e140100'+'00'*16, line=1,
                     fields=['甲・乙', '', 'あ\n \\2\n'], display='甲・乙あ2')
        second = dict(first, code=20, line=2, op_hex='5e140200'+'00'*16,
                      fields=['', 'voice', 'い\n'], display='い')
        result = audit([first, second])
        if result != dict(message=2, lines=2, named=1, names=1, unnamed_voiced=1, wraps=1, escapes=1):
            raise ValueError(result)
        try:
            audit([first, dict(second, line=3)])
        except ValueError:
            pass
        else:
            raise ValueError('Missing line accepted')
    elif args.mapping:
        with args.mapping.open(encoding='utf-8-sig') as stream:
            result = audit(map(json.loads, stream))
    else:
        parser.error('Pass a mapping or --self-test')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
