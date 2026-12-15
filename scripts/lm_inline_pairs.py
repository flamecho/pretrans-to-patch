import argparse
import hashlib
import json
from itertools import groupby
from pathlib import Path


def identity(row):
    if row['kind'] == 'choice':
        return row['script'], row['command'], None
    if row['kind'] == 'merged' or row['page'] is None:
        raise ValueError('Expected a native segment with a page number')
    return row['script'], row['command'], row['page']


def project(records):
    seen = set()
    output = []
    for key, items in groupby(records, identity):
        group = list(items)
        if key in seen or (key[2] is None and len(group) != 1):
            raise ValueError(f'Ambiguous page {key}')
        seen.add(key)
        first = len(output) + 1
        for index, row in enumerate(group):
            if index and (row.get('name') or not group[index-1]['boundary'].startswith('{PAUSE')):
                raise ValueError(f'Unexpected continuation {key}')
            if not row['text'].strip() or row['text'].splitlines() != [row['text']]:
                raise ValueError('Expected one nonempty line')
            output.append(dict(row, click_line=row['line'], line=len(output)+1))
        if len(group) > 1:
            output.append(dict(line=len(output)+1, kind='merged', script=key[0], command=key[1],
                               page=key[2], segment_lines=list(range(first, len(output)+1)),
                               text=''.join(row['text'] for row in group)))
    return output


def verify(rows):
    native = []
    for row in rows:
        if row['kind'] != 'merged':
            original = row.copy()
            original['line'] = original.pop('click_line')
            if original['line'] != len(native)+1:
                raise ValueError('Invalid click sequence')
            native.append(original)
    if not native or project(native) != rows:
        raise ValueError('Invalid merged rows or references')
    digest = hashlib.sha256(b'\xef\xbb\xbf')
    for row in rows:
        digest.update((row['text']+'\n').encode('utf8'))
    return dict(lines=len(rows), native=len(native), merged=len(rows)-len(native), sha256=digest.hexdigest())


def self_test():
    first = dict(script='demo', command=1, page=0, kind='named', name='？？',
                 line=1, text='？？「あ', boundary='{PAUSE ""}')
    second = dict(first, line=2, kind='story', name='', text='い」', boundary='<PG>')
    rows = project([first, second, dict(second, line=3, page=2, text='雨'),
                    dict(line=4, script='demo', command=2, kind='choice', text='進む')])
    if verify(rows)['merged'] != 1 or rows[2]['text'] != '？？「あい」':
        raise ValueError('Projection failed')
    rows[2]['segment_lines'] = [2]
    try:
        verify(rows)
    except ValueError:
        return 'OK'
    raise ValueError('Invalid references accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Verify single-file LiveMaker paired mappings without reading TXT')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--verify', type=Path, help='Final JSONL with click_line, page and merged segment_lines')
    mode.add_argument('--self-test', action='store_true', help='Check synthetic pages, choice and invalid references')
    args = parser.parse_args()
    print(self_test() if args.self_test else json.dumps(verify(list(map(json.loads, args.verify.read_bytes().splitlines())))))
