import argparse
import json
from pathlib import Path


def pages(tokens):
    page = 1
    segments = []
    chunks = []
    spans = []
    for index, kind, value, condition in tokens + [[None, 'TWdOpeReturn', '<PG>', None]]:
        if condition is not None:
            raise ValueError(f'Conditional glyph at {index}')
        if kind == 'TWdChar':
            if value:
                chunks.append(value)
                spans.append([index, len(value)])
            continue
        if kind == 'TWdOpeEvent':
            event = value[0].lstrip('\x01')
            if event not in ('PAUSE', 'MESEND'):
                if event == 'WAIT' and len(value) > 1 and value[1].isdigit():
                    continue
                if event in ('', 'QUAKE', 'CREATECG', 'CHANGECG', 'DELETECG', 'PLAYSND', 'STOPSND', 'MENUENABLED', 'MESON', 'MESOFF'):
                    continue
                raise ValueError(f'Check event at {index}: {value}')
            end = event == 'MESEND'
        elif kind == 'TWdOpeReturn' and value in ('<BR>', '<PG>'):
            if value == '<BR>':
                continue
            end = True
        else:
            raise ValueError(f'Check glyph at {index}: {kind}')
        if chunks:
            segments.append(dict(text=''.join(chunks), glyphs=spans))
            chunks, spans = [], []
        if end:
            if segments:
                result = dict(page=page, clicks=segments)
                if len(segments) > 1:
                    result['combined'] = ''.join(segment['text'] for segment in segments)
                yield result
            page += 1
            segments = []


def self_test():
    tokens = [[0, 'TWdChar', '甲', None], [1, 'TWdOpeReturn', '<BR>', None],
              [2, 'TWdOpeEvent', ['\x01PAUSE'], None], [3, 'TWdOpeEvent', ['PAUSE'], None],
              [4, 'TWdChar', '乙', None], [5, 'TWdOpeEvent', ['WAIT', '500'], None],
              [6, 'TWdChar', '丙', None], [7, 'TWdOpeReturn', '<PG>', None],
              [8, 'TWdChar', '丁', None], [9, 'TWdOpeEvent', ['QUAKE'], None]]
    first, last = pages(tokens)
    if first['combined'] != '甲乙丙' or len(first['clicks']) != 2 or 'combined' in last:
        raise ValueError('Page mismatch')
    try:
        list(pages([[0, 'TWdOpeEvent', ['WAIT', 'CLICK'], None]]))
    except ValueError:
        return
    raise ValueError('Unverified click event accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Group one LiveMaker TpWord102 token array into clicks and pages. JSON to stdout.')
    parser.add_argument('tokens', nargs='?', type=Path, help='JSON array of [glyph index, kind, value, condition]')
    parser.add_argument('--self-test', action='store_true')
    options = parser.parse_args()
    if options.self_test:
        self_test()
        print('OK')
    elif options.tokens:
        print(json.dumps(list(pages(json.loads(options.tokens.read_bytes())))))
    else:
        parser.error('Supply tokens or --self-test')
