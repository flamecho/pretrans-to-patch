"""List Utage Text cell positions and commands without inferring visibility."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '_lib'))
import utage_book


def positions(book, offset):
    for sheet in book['sheets']:
        rows = sheet['rows']
        if not rows:
            continue
        header = rows[sheet['header_row']]['cells']
        if 'Text' not in header or 'Command' not in header:
            continue
        text, command = header.index('Text'), header.index('Command')
        for row in rows[sheet['header_row'] + 1:]:
            cells = row['cells']
            if len(cells) > text and cells[text]:
                yield dict(sheet=sheet['name'], index=row['index'], comment=row['comment'],
                           command=cells[command] if command < len(cells) else '',
                           offset=offset + row['spans'][text]['start'] + 4,
                           size=len(cells[text].encode('utf8')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('asset', type=Path, nargs='?')
    parser.add_argument('--offset', type=int, help='Absolute object start in bytes')
    parser.add_argument('--size', type=int, help='Serialized object length in bytes')
    parser.add_argument('--diagnose-lengths', action='store_true',
                        help='Read-only: report stale UTF-16 totals on stderr; keep all structural checks')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        rows = [dict(cells=['Command', 'Text']), dict(index=7, cells=['Bgm', '例'],
                comment=0, spans=[{}, {'start': 24}])]
        book = dict(sheets=[dict(name='Test', rows=rows, header_row=0)])
        assert list(positions(book, 100)) == [dict(sheet='Test', index=7, comment=0,
                                                   command='Bgm', offset=128, size=3)]
        print('OK')
        return
    if not args.asset or args.offset is None or args.offset < 0 or not args.size or args.size < 0:
        parser.error('Supply ASSET --offset N --size N or --self-test')
    if args.offset + args.size > args.asset.stat().st_size:
        parser.error('Object extends beyond asset')
    with args.asset.open('rb') as stream:
        stream.seek(args.offset)
        raw = stream.read(args.size)
    if args.diagnose_lengths:
        diagnostic = utage_book.diagnose(raw)
        book = diagnostic['book']
        print(json.dumps(dict(mode='read-only-diagnostic',
                              bytes_consumed=diagnostic['bytes_consumed'],
                              length_mismatches=diagnostic['length_mismatches']),
                         ensure_ascii=False), file=sys.stderr)
    else:
        book = utage_book.parse(raw)
    for record in positions(book, args.offset):
        print(json.dumps(record, ensure_ascii=False))


if __name__ == '__main__':
    main()
