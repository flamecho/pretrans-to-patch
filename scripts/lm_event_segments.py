"""Split normalized LiveMaker events after confirming the game's message handlers."""
import argparse
import json
from pathlib import Path


EXAMPLE = {'variables': {'name': '甲'}, 'events': [
    ['Var', 'name'], ['LINE', ''], ['Char', '「上'], ['PAUSE', ''],
    ['Char', '中'], ['WAIT', '7500 CLICK SKIP'], ['Char', '下」'],
    ['PG', ''], ['MESEND', '']]}


def segments(events, variables):
    page = 1
    parts = []
    for index, (kind, value) in enumerate(events):
        if kind in ('Var', 'Char'):
            parts.append(variables[value] if kind == 'Var' else value)
        elif kind in ('PAUSE', 'PG', 'MESEND'):
            text = ''.join(parts)
            if text.strip():
                yield dict(page=page, end=index, boundary=kind, text=text)
            parts.clear()
            if kind != 'PAUSE':
                page += 1
        elif kind not in ('LINE', 'WAIT', 'PAUSEMEDIA'):
            raise ValueError((index, kind))
    if parts:
        raise ValueError('Missing final boundary')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--example', action='store_true', help='Print synthetic JSON input template')
    group.add_argument('--self-test', action='store_true')
    group.add_argument('--input', type=Path, help='UTF-8 JSON containing events and variables')
    args = parser.parse_args()
    if args.example:
        print(json.dumps(EXAMPLE, ensure_ascii=False))
    elif args.self_test:
        rows = list(segments(**EXAMPLE))
        assert [(row['text'], row['page'], row['end']) for row in rows] == [('甲「上', 1, 3), ('中下」', 1, 7)]
        print('PASS')
    else:
        for record in segments(**json.loads(args.input.read_text('utf-8-sig'))):
            print(json.dumps(record, ensure_ascii=False))
