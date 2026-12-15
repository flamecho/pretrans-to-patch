import argparse
import hashlib
import json
import re
import struct
from collections import Counter
from pathlib import Path

SOURCE = '94cba1903f5f1eeded7354b3ba787fbc150f13b3e415fbebb80f545b2b5f53c1'
RESULT = 'e5498a7a6fc6ca1519b98059c04347810695d1ea9d36e2f3b41e82289fde9fb7'
LOOPS = {820: 960, 2320: 2448, 6080: 6208}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def number(data):
    require(len(data) in (2, 4), 'truncated field')
    return int.from_bytes(data, 'little')


def records(data):
    pos = 0
    while pos < len(data):
        size, opcode = struct.unpack_from('<HH', data, pos)
        require(4 <= size <= len(data) - pos, pos)
        yield pos, opcode, data[pos:pos + size]
        pos += size + size % 2


def clean(text):
    text = re.sub(r'\$\[(.*?)\$/(.*?)\$\]', r'\1', text, flags=re.S)
    text = re.sub(r'\$b|\$j[02]|\$A1|\$C\([0-9,]+\)', '', text)
    text = text.replace('$3', 'タマ').replace('\n', '').replace('\r', '').strip()
    require(not re.search(r'[$@#\x00-\x1f]', text), text)
    return text


def display(parts):
    text = ''.join(part['source'].split('#')[0] for part in parts)
    speaker = ''
    if text.startswith('@'):
        _, speaker, text = text.split('@', 2)
        speaker = clean(speaker)
    text = clean(text)
    kind = '旁白' if not speaker else '心理' if text.startswith('（') else '对白'
    return dict(kind=kind, speaker=speaker, text=text, parts=parts)


def menu(raw, table, indices):
    stop = 16 + 2 * number(raw[14:16])
    require(stop <= len(raw) - 2, 'menu size')
    labels = raw[16:stop].decode('utf-16le').rstrip('\0').split('$d')
    require(len(labels) == number(raw[-2:]), 'menu count')
    cursor = 12
    items = []
    for label in labels:
        length = number(table[cursor:cursor + 2])
        cursor += 2
        dest = table[cursor:cursor + 2 * length].decode('utf-16le')
        cursor += 2 * length
        require(table[cursor:cursor + 2] == b'\0\0', 'destination terminator')
        offset = number(table[cursor + 2:cursor + 6])
        cursor += 6
        require(offset in indices[dest], (dest, offset))
        items.append(dict(source=label, target=[dest, offset],
                          text=clean(re.sub(r'^\[\(#[^]]+\]', '', label))))
    require(cursor == len(table), 'jump table size')
    return items


def extract(data, output):
    require(digest(data) == SOURCE, 'unsupported SCRIPT.PAK')
    head, count, _, unit = struct.unpack_from('<4I', data)
    names = data[40 + 8 * count:head].decode('ascii').strip('\0').split('\0')
    require((head, count, unit) == (5264, 337, 4) and len(set(names)) == len(names) == count, 'directory')
    members, scripts = [], {}
    for index, name in enumerate(names):
        position, size = struct.unpack_from('<II', data, 40 + 8 * index)
        start = position * unit
        blob = data[start:start + size]
        require(len(blob) == size, name)
        members.append([name, start, size, digest(blob)])
        if index < 326:
            scripts[name] = list(records(blob))
    indices = {name: {entry[0]: index for index, entry in enumerate(seq)} for name, seq in scripts.items()}
    system = scripts['z_sys03']
    options = {}
    for index, (pos, opcode, raw) in enumerate(system):
        if opcode == 0x126:
            _, jump, table = system[index + 1]
            require(jump == 0x110, pos)
            options[pos] = menu(raw, table, indices)
    stats, seen = Counter(), set()
    lines, mapping, branches, calls = [], [], [], []

    def emit(item):
        require(item['text'], item)
        lines.append(item.get('speaker', '') + item['text'])
        stats[item['kind']] += 1
        mapping.append(dict(item, line=len(lines)))

    for name, seq in scripts.items():
        skip, parts = set(), []
        for index, (pos, opcode, raw) in enumerate(seq):
            if opcode != 0x113 or b'((#12001!=0))' not in raw:
                continue
            mid = indices[name][number(raw[-4:])]
            require(mid > index and seq[mid - 1][1] == 0x10f, pos)
            end = indices[name][number(seq[mid - 1][2][-4:])]
            pair = [[entry[0] for entry in block if entry[1] == 0x323]
                    for block in (seq[index + 1:mid - 1], seq[mid:end])]
            require(len(pair[0]) == len(pair[1]) > 0, pos)
            branches.append([name, pos, *pair])
            skip.update(pair[1])
        for pos, opcode, raw in seq:
            if opcode == 0x115 and b'z_sys03\0' in raw:
                entry = number(raw[-4:])
                choice = LOOPS.get(entry, entry)
                calls.append([name, pos, entry])
                if choice in options:
                    require(not parts and choice not in seen, choice)
                    seen.add(choice)
                    for option in options[choice]:
                        emit(dict(option, kind='选项', script=name, call=pos, menu=choice))
            if opcode != 0x323:
                continue
            stats['消息记录'] += 1
            require(len(raw) >= 15 and raw[-1] in (5, 11) and raw[-3:-1] == b'\0\0', pos)
            item = dict(offset=pos, voice=number(raw[8:10]), tail=raw[-1],
                        source=raw[12:-3].decode('utf-16le'), raw=raw.hex())
            if name.startswith('z_') or pos in skip:
                reason = '测试' if name.startswith('z_') else '改名分支'
                stats[reason] += 1
                mapping.append(dict(script=name, kind=reason, line=None, parts=[item]))
                continue
            parts.append(item)
            if raw[-1] == 11:
                emit(dict(display(parts), script=name))
                parts = []
        require(not parts, name)
    require(seen == set(options) and len(seen) == 68 and stats['选项'] == 160, 'menus')
    require(sum(len(row.get('parts', [])) for row in mapping) == 33323, 'coverage')
    result = ('\n'.join(lines) + '\n').encode('utf-8-sig')
    require(digest(result) == RESULT, 'reading text mismatch')
    summary = dict(stats, lines=len(lines), size=len(result), sha256=RESULT, branches=len(branches))
    output.mkdir()
    (output / '[NS-JP]軍靴をはいた猫.txt').write_bytes(result)
    for filename, value in [('成员', members), ('分支', dict(names=branches, options=options, calls=calls)), ('统计', summary)]:
        (output / (filename + '.json')).write_text(json.dumps(value, ensure_ascii=False), encoding='utf8')
    with (output / '映射.jsonl').open('x', encoding='utf8', newline='\n') as stream:
        for row in mapping:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(summary)


def self_test():
    parts = [dict(source=text) for text in ('@$3@「$b前#別', '後」', '')]
    row = display(parts)
    require(row['speaker'] + row['text'] == 'タマ「前後」', 'display')
    table = bytes(12) + struct.pack('<HHHI', 1, 65, 0, 8)
    for suffix in ('', '\0'):
        label = ('[(#1!=1),]$[字$/じ$]' + suffix).encode('utf-16le')
        raw = bytes(14) + struct.pack('<H', len(label) // 2) + label + b'\x01\0'
        require(menu(raw, table, {'A': {8}})[0]['text'] == '字', 'ruby')
    require(list(records(struct.pack('<HHxxHH', 5, 1, 4, 2)))[1][0] == 6, 'alignment')
    print('PASS: display, ruby with/without NUL, jump, alignment')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Gunka NS verified SCRIPT.PAK only. Python 3.10+, standard library.')
    parser.add_argument('pak', nargs='?', type=Path, help='exported SCRIPT.PAK')
    parser.add_argument('output', nargs='?', type=Path, help='new directory, must not exist')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--describe', action='store_true', help='print JSON argument template')
    mode.add_argument('--self-test', action='store_true', help='run synthetic tests in memory')
    args = parser.parse_args()
    if args.describe:
        print(json.dumps(dict(pak='SCRIPT.PAK', output='NEW_DIR', sha256=SOURCE, python='3.10+', dependencies=[])))
    elif args.self_test:
        self_test()
    elif args.pak and args.output:
        extract(args.pak.read_bytes(), args.output)
    else:
        parser.error('provide pak and output')
