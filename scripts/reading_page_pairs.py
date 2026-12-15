import argparse
import csv
import hashlib
import json
from pathlib import Path


def verify(records, pages):
    hashes = [hashlib.sha256(b'\xef\xbb\xbf') for _ in range(3)]
    counts = [0, 0, 0]
    for page in pages:
        start, stop = int(page['点击起行']), int(page['点击末行'])
        group = records[start-1:stop]
        if start != counts[0]+1 or not group or stop > len(records):
            raise ValueError(f'Invalid span {start}-{stop}')
        for number, row in enumerate(group, start):
            if (row['line'] != number or row['script'] != page['脚本']
                    or row['command'] != int(page['指令']) or not row['text'].strip()
                    or len(row['text'].splitlines()) != 1):
                raise ValueError(f'Invalid source at {number}')
        if any(row.get('name') for row in group[1:]) or (
                len(group) > 1 and any(row['kind'] == 'choice' for row in group)):
            raise ValueError(f'Unexpected merge at {start}')
        parts = [row['text'] for row in group]
        whole = ''.join(parts)
        paired = parts + ([whole] if len(parts) > 1 else [])
        if (int(page['整页版行']) != counts[1]+1 or int(page['对照起行']) != counts[2]+1
                or int(page['对照末行']) != counts[2]+len(paired)
                or page['点击分段'] != ' ⏵ '.join(parts) or page['整页文字'] != whole):
            raise ValueError(f'Page mismatch at {start}')
        for index, lines in enumerate((parts, [whole], paired)):
            counts[index] += len(lines)
            hashes[index].update(('\n'.join(lines)+'\n').encode('utf8'))
    if not records or counts[0] != len(records):
        raise ValueError('Incomplete coverage')
    return dict(zip(('click', 'page', 'paired'), [dict(lines=count, sha256=digest.hexdigest())
                for count, digest in zip(counts, hashes)]))


def self_test():
    records = [dict(line=number, script='sample', command=2, text=text, kind='story')
               for number, text in enumerate(['？？「あ', 'い」'], 1)]
    page = dict(点击起行=1, 点击末行=2, 脚本='sample', 指令=2, 整页版行=1,
                对照起行=1, 对照末行=3, 点击分段='？？「あ ⏵ い」', 整页文字='？？「あい」')
    if verify(records, [page])['paired']['lines'] != 3:
        raise ValueError('Invalid paired count')
    try:
        verify(records, [dict(page, 对照末行=2)])
    except ValueError:
        return 'OK'
    raise ValueError('Invalid page passed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Check mapped page ranges and UTF-8 BOM/LF reading hashes without TXT inputs')
    parser.add_argument('--mapping', type=Path, help='JSONL with line, script, command, kind, text and optional name')
    parser.add_argument('--pages', type=Path, help='逐页对照.tsv with Lethe-style column names')
    parser.add_argument('--self-test', action='store_true', help='Run synthetic positive and negative checks')
    args = parser.parse_args()
    if args.self_test:
        print(self_test())
    elif args.mapping and args.pages:
        with args.pages.open(encoding='utf-8-sig', newline='') as stream:
            print(json.dumps(verify(list(map(json.loads, args.mapping.read_bytes().splitlines())),
                                    csv.DictReader(stream, delimiter='\t'))))
    else:
        parser.error('Supply --mapping and --pages or --self-test')
