"""Check HMO/HSL reading-map metadata without opening the source or output TXT."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re


def audit(rows):
    counts = Counter()
    names = set()
    groups = set()
    previous = -1
    for row in rows:
        kind = row['kind']
        counts[kind] += 1
        if row['code'] <= previous:
            raise ValueError('Instruction order')
        previous = row['code']
        if kind in ('message', 'blank'):
            raw = row['raw']
            name = ''.join(re.findall(r'\\a([^;]+);', raw))
            mode = 'auto' if '\\s' in raw else 'wait'
            if not raw.endswith('\\k') or raw.count('\\k') != 1 or mode != row['advance']:
                raise ValueError(f'Advance at {previous}')
            if name != row['name'] or (kind == 'blank') == bool(row['display'].strip()):
                raise ValueError(f'Name or blank at {previous}')
            if name:
                names.add(name)
                counts['named'] += 1
            counts[mode] += 1
            counts['wraps'] += raw.count('\\n')
        elif kind in ('choice', 'menu'):
            groups.add((kind, row['group']))
        else:
            raise ValueError(kind)
        included = kind in ('message', 'choice')
        counts['lines'] += int(included)
        if row['line'] != (counts['lines'] if included else None):
            raise ValueError(f'Line at {previous}')
    return dict(counts, names=len(names), groups=len(groups))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mapping', nargs='?', type=Path, help='HMO/HSL JSONL map')
    parser.add_argument('--self-test', action='store_true', help='Run synthetic cases only')
    args = parser.parse_args()
    if args.self_test:
        first = dict(kind='message', code=1, raw=r'\s\a甲;あ\nい\k', name='甲',
                     advance='auto', display='甲あい', line=1)
        blank = dict(kind='blank', code=7, raw=r'　\k', name='', advance='wait', display='　', line=None)
        result = audit([first, blank, dict(code=13, kind='choice', group=1, line=2)])
        if result != dict(message=1, blank=1, named=1, names=1, auto=1, wait=1,
                          wraps=1, lines=2, choice=1, groups=1):
            raise ValueError(result)
        try:
            audit([dict(first, advance='wait')])
        except ValueError:
            pass
        else:
            raise ValueError('Automatic advance misclassified')
    elif args.mapping:
        with args.mapping.open(encoding='utf-8-sig') as stream:
            result = audit(map(json.loads, stream))
    else:
        parser.error('Pass a mapping or --self-test')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
