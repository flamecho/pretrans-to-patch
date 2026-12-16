"""Project verified KAGEX free-mode scenes into reading records."""
import argparse
import json
import re
from pathlib import Path


def project(lines, names):
    plate = ''
    parts = []
    for number, raw in enumerate([*lines, ''], 1):
        if not raw or raw.startswith(('@次 ', '*')):
            if parts:
                display = plate[1:-1].split('/')[-1].strip()
                yield dict(boundary='branch' if raw else 'blank' if number <= len(lines) else 'eof',
                           plate=plate, positions=[pos for pos, value in parts],
                           text=display + ''.join(value for pos, value in parts))
                parts = []
                plate = ''
            if plate:
                raise ValueError(f'orphan nameplate at {number}')
            continue
        if raw.startswith((';', '@')):
            if re.match(r'@(?:l|p|r|linemode)(?:\s|$)', raw):
                raise ValueError(f'unsupported line mode or wait at {number}')
            continue
        if raw.startswith('【'):
            if parts or plate or not raw.endswith('】'):
                raise ValueError(f'check name boundary at {number}')
            plate = raw
            continue
        if raw.startswith('[選択追加 '):
            match = re.search(r'\btext="([^"]+)"', raw)
            if not match or parts or plate:
                raise ValueError(f'check choice at {number}')
            yield dict(boundary='seladd', positions=[number], text=match[1], command=raw)
            continue
        if re.search(r'\[(?:l|p|r|linemode)(?:\s|\])', raw):
            raise ValueError(f'unsupported wait or line mode at {number}')
        for macro, value in names.items():
            raw = raw.replace(f'[{macro}]', value)
        raw = re.sub(r'\[font size=(?:\d+|default)\]', '', raw)
        if not raw or re.fullmatch(r'\[[^\[\]]+\]', raw):
            continue
        if '[' in raw or ']' in raw:
            raise ValueError(f'unknown inline tag at {number}')
        parts.append((number, raw))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene', type=Path, help='one plain scene with verified free mode')
    parser.add_argument('--config', required=True, type=Path, help='JSON with encoding and names')
    args = parser.parse_args()
    config = json.loads(args.config.read_text('utf-8-sig'))
    lines = args.scene.read_text(config['encoding']).splitlines()
    for row in list(project(lines, config['names'])):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == '__main__':
    main()
