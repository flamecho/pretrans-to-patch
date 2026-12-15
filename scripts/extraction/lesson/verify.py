"""Verify the lesson download edition's flat reading text and source map."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from reader import check, read


def literal(field):
    data = field[-1]
    check(data[:1] == b'M' and int.from_bytes(data[1:3], 'little') == len(data) - 3, 'literal size')
    check(data[3] in (34, 39) and data[3] == data[-1], 'literal quotes')
    return data[4:-1].decode('cp932')


def reconstruct(package):
    source, blocks = read(package)
    names = {}
    marks = set()
    for opcode, _, line, fields in blocks[158]:
        if opcode != 43 or not 14 <= line <= 74:
            continue
        call = literal(fields[0])
        if call == 'es.CHAR.NAME.MARK.SET':
            marks.add(literal(fields[1]))
        elif call == 'es.CHAR.NAME':
            names[literal(fields[1])] = literal(fields[2])
    check(marks == set('「『（') and len(names) == 20, 'name definitions')
    totals = Counter()
    rows = []
    order = [214, *range(180, 214), *range(215, 241)]
    check(set(order) == {num for num, (name, _) in source.items() if '\\userscript\\' in name.lower()}, 'scope')
    for script in order:
        words = []
        waits = 0
        for index, (opcode, _, line, fields) in enumerate(blocks[script]):
            if opcode == 108:
                words.append((index, line, fields[0][-1].decode('cp932')))
                totals['word'] += 1
            elif opcode == 81:
                waits += 1
                if not words:
                    totals['empty'] += 1
                    continue
                check({item[1] for item in words} == {line}, (script, index, 'word line'))
                message = ''.join(item[2] for item in words)
                head = re.split('[「『（]', message, maxsplit=1)[0]
                if head in names and head != message:
                    totals['named'] += 1
                    totals['alias'] += int(names[head] != head)
                    message = names[head] + message[len(head):]
                text, ruby = re.subn('≪([^≪≫／]+)／[^≪≫／]+≫', r'\1', message)
                check(not set(text).intersection('≪≫／'), (script, index, 'unresolved marker'))
                totals['ruby'] += ruby
                totals['message'] += 1
                totals['merged'] += int(len(words) > 1)
                rows.append((script, line, 'message', text, [item[0] for item in words]))
                words.clear()
            elif opcode == 43 and literal(fields[0]) == 'ES.SEL.SET':
                check(not words, (script, index, 'selection within message'))
                options = [(field[0], literal(field)) for field in fields[1:] if 33 <= field[0] <= 42]
                check([key for key, text in options if text] == [33, 34], (script, index, 'options'))
                for _, text in options:
                    if text:
                        rows.append((script, line, 'choice', text, [index]))
                        totals['choice'] += 1
        check(not words and waits == source[script][1][-1], (script, 'wait reconciliation', waits))
    expected = dict(word=8614, empty=43, named=3035, alias=21, ruby=23, message=8609, merged=4, choice=22)
    check(totals == Counter(expected), totals)
    return rows, totals


def verify(package, output, mapping):
    rows, totals = reconstruct(package)
    raw = output.read_bytes()
    data = mapping.read_bytes()
    lines = raw.decode('utf-8-sig').splitlines()
    check(raw == ('\n'.join(lines) + '\n').encode('utf-8-sig') and all(text.strip() for text in lines), 'TXT format')
    records = data.decode('utf-8-sig').splitlines()
    check(len(lines) == len(records) == len(rows), ('row count', len(lines), len(records), len(rows)))
    for number, (source_row, text, record) in enumerate(zip(rows, lines, records), 1):
        item = json.loads(record)
        check(number == item['id'] and text == source_row[3], (number, 'TXT or id'))
        indices = [part['op_index'] for part in item['parts']]
        mapped = (item['script'], item['line'], item['kind'], item['text'], indices)
        check(mapped == source_row, (number, 'map', source_row[:3], indices))
    return dict(rows=len(rows), counts=totals, txt_sha256=sha256(raw).hexdigest(), map_sha256=sha256(data).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('mapping', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.package, args.output, args.mapping), ensure_ascii=False))
