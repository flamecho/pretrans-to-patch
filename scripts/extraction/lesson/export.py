"""Export the CP932 reading view and its provenance into a fresh directory."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import unicodedata
from collections import Counter
from reader import read, check, PACKAGE


TITLE = '[PC]lesson -レッスン-'
ORDER = [214, *range(180, 214), *range(215, 241)]
RUBY = re.compile('≪([^≪／≫]+)／([^≪／≫]+)≫')


def literal(data):
    check(data[:1] == b'M' and int.from_bytes(data[1:3], 'little') == len(data) - 3, data[:15])
    check(data[3] == data[-1] and data[3] in (34, 39), data[:15])
    return data[4:-1].decode('cp932')


def definitions(blocks):
    names = {}
    marks = []
    for index, (opcode, param, line, fields) in enumerate(blocks[158]):
        if opcode != 43:
            continue
        call = literal(fields[0][-1])
        if call == 'es.CHAR.NAME.MARK.SET':
            marks.append(literal(fields[1][-1]))
        if call == 'es.CHAR.NAME':
            key = literal(fields[1][-1])
            names[key] = dict(display=literal(fields[2][-1]), line=line, op_index=index)
    check(len(names) == 20 and marks == list('「『（'), (names, marks))
    ruby = [literal(fields[1][-1]) for opcode, param, line, fields in blocks[168]
            if opcode == 53 and line in (42, 45, 46, 47)]
    check(ruby == ['RUBY', '≪', '／', '≫'], ruby)
    return names, marks


def part(index, line, field, raw):
    keyword, kind, assign, offset, value = field
    return dict(op_index=index, line=line, keyword=keyword, kind=kind, assign=assign,
                expr_offset=offset, size=len(value), raw=raw, hex=value.hex())


def collect(package):
    source, blocks = read(package)
    names, marks = definitions(blocks)
    missing = set(source) - set(blocks)
    check(missing == {46, 47, 93, 95, 98, 99, 148, 149}, missing)
    check(not any(op == 108 for num in blocks if num < 180 for op, *_ in blocks[num]), 'system WORD')
    scripts = {num: dict(path=path, metadata=info, commands=len(blocks.get(num, [])),
                         role='definition' if num in missing else 'user' if num in ORDER else 'support')
               for num, (path, info) in source.items()}
    records = []
    empty = []
    calls = Counter()
    controls = []
    for num in ORDER:
        pending = []
        awaiting = []
        counts = Counter()
        for index, (opcode, param, line, fields) in enumerate(blocks[num]):
            if pending:
                check(opcode in (108, 112, 81) and pending[0]['line'] == line, (num, index))
            base = dict(script=num, line=line, member=f'yst{num:05d}.ybn', source=source[num][0])
            if opcode == 108:
                check(len(fields) == 1 and fields[0][:3] == (0, 0, 0), base)
                pending.append(part(index, line, fields[0], fields[0][-1].decode('cp932')))
                counts['words'] += 1
            elif opcode == 112:
                control = dict(**base, op_index=index, expression=fields[0][-1].hex())
                controls.append(control)
                awaiting.append(index)
            elif opcode == 81:
                counts['returns'] += 1
                end = dict(op_index=index, native_id=fields[0][0], controls=awaiting)
                awaiting = []
                if not pending:
                    empty.append(dict(**base, boundary=end))
                    counts['empty'] += 1
                    continue
                text = ''.join(item['raw'] for item in pending)
                speaker = next((key for key in names if any(text.startswith(key + mark) for mark in marks)), '')
                display = names[speaker]['display'] if speaker else ''
                ruby = RUBY.findall(text)
                text = display + RUBY.sub(r'\1', text[len(speaker):])
                records.append(dict(**base, id=len(records) + 1, kind='message', parts=pending,
                                    boundary=end, speaker_key=speaker, speaker=display, ruby=ruby, text=text))
                counts['messages'] += 1
                counts['named'] += bool(speaker)
                counts['aliases'] += speaker != display
                counts['ruby'] += len(ruby)
                pending = []
            elif opcode == 43:
                call = literal(fields[0][-1])
                calls[call] += 1
                if call != 'ES.SEL.SET':
                    continue
                options = [(field, literal(field[-1])) for field in fields[1:] if 33 <= field[0] <= 42]
                check([field[0] for field, text in options if text] == [33, 34], (num, line, options))
                for field, text in options:
                    if text:
                        records.append(dict(**base, id=len(records) + 1, kind='choice', option=field[0] - 32,
                                            parts=[part(index, line, field, text)], text=text))
                        counts['choices'] += 1
        check(not pending and not awaiting, num)
        check(counts['returns'] == source[num][1][-1] == counts['empty'] + counts['messages'], (num, counts))
        scripts[num]['counts'] = dict(counts)
    totals = sum((Counter(scripts[num]['counts']) for num in ORDER), Counter())
    check(totals == Counter(words=8614, returns=8652, empty=43, messages=8609, choices=22,
                            named=3035, aliases=21, ruby=23), totals)
    evidence = dict(package_sha256=PACKAGE, order=ORDER, scripts=scripts, names=names, marks=marks,
                    calls=calls, empty=empty, controls=controls, totals=totals,
                    merged=[row['id'] for row in records if len(row['parts']) > 1])
    return records, evidence


def build(package, directory):
    records, evidence = collect(package)
    counts = Counter()
    first = {}
    for row in records:
        text = row['text']
        check(text.strip() and not any(char in text for char in '≪≫／\ufffd'), row['id'])
        for left, right in ('「」', '『』', '（）'):
            check(text.count(left) == text.count(right), (row['id'], left))
        counts.update(text)
        for char in text:
            check(ord(char) >= 128 and unicodedata.category(char)[0] != 'C', (row['id'], repr(char)))
            first.setdefault(char, (row['id'], row['script'], row['line']))
    payload = ''.join(row['text'] + '\n' for row in records).encode('utf-8-sig')
    digest = sha256(payload).hexdigest()
    evidence.update(txt_sha256=digest, bytes=len(payload), lines=len(records), characters=counts.total(), distinct=len(counts))
    ledger = io.StringIO(newline='')
    writer = csv.writer(ledger, lineterminator='\n')
    writer.writerow(['字符', '码位', '次数', '首次TXT行', 'YSTB编号', '源行', 'TXT_SHA256'])
    for char in sorted(counts):
        writer.writerow([char, f'U+{ord(char):04X}', counts[char], *first[char], digest])
    mapping = ''.join(json.dumps(dict(row, txt_sha256=digest), ensure_ascii=False) + '\n' for row in records)
    outputs = {'.txt': payload, '_映射.jsonl': mapping.encode(), '_字符台账.csv': ledger.getvalue().encode('utf-8-sig'),
               '_结构.json': (json.dumps(evidence, ensure_ascii=False, indent=2) + '\n').encode()}
    directory.mkdir(parents=True, exist_ok=False)
    for suffix, data in outputs.items():
        with (directory / (TITLE + suffix)).open('xb') as stream:
            stream.write(data)
        print(suffix, len(data), sha256(data).hexdigest())
    print(evidence['totals'], len(counts), counts.total(), evidence['merged'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('directory', type=Path)
    arguments = parser.parse_args()
    build(arguments.package, arguments.directory)
