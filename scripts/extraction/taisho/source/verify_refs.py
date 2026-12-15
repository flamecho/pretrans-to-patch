from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import struct
import re


def read_archive(path):
    raw = path.read_bytes()
    magic, count = struct.unpack_from('<6sH', raw)
    assert magic == b'mrgd00'
    base = 8 + count * 8
    headers = list(struct.iter_unpack('<4H', raw[8:base]))
    starts = [base + sector * 2048 + offset for sector, offset, upper, lower in headers] + [len(raw)]
    members = []
    for index, (sector, offset, upper, lower) in enumerate(headers):
        start, stop = starts[index:index + 2]
        padding = (stop - start - lower) % 65536
        assert 0 <= padding <= 16 and stop >= start + padding, (path, index, padding)
        assert raw[stop - padding:stop] == bytes([255]) * padding, (path, index)
        members.append(raw[start:stop - padding])
    return members


def decompress(data):
    magic, length = struct.unpack_from('<4sI', data)
    assert magic == b'MZX0'
    position = 8
    ring = [65535] * 64
    write = 0
    words = []
    remaining = 0
    while len(words) * 2 < length:
        if remaining <= 0:
            remaining, last = 4096, 65535
        flag = data[position]
        position += 1
        mode = flag & 3
        count = 1 if mode == 2 else (flag >> 2) + 1
        remaining -= count
        if mode == 1:
            distance = data[position] + 1
            position += 1
        for _ in range(count):
            if mode == 1:
                last = words[-distance]
            elif mode == 2:
                last = ring[flag >> 2]
            elif mode == 3:
                last = 65535 ^ struct.unpack_from('<H', data, position)[0]
                position += 2
                ring[write] = last
                write = (write + 1) % 64
            words.append(last)
    assert position == len(data) and 0 <= len(words) * 2 - length < 128, (position, len(data), length)
    return struct.pack(f'<{len(words)}H', *words)[:length]


def scripts(path):
    members = read_archive(path)
    names = [row[0].decode('ascii') for row in struct.iter_unpack('30s2x', members[0])]
    assert len(names) == len(members) - 2 and not names[-1].strip('\0')
    for name, data in zip(names[:-1], members[3:], strict=True):
        yield name.rstrip('\0'), decompress(data).decode('cp932')


def inspect_scripts(path):
    totals = Counter()
    script_counts = {}
    choices = []
    deferred = []
    orphan = []
    digest = hashlib.sha256()
    for name, text in scripts(path):
        assert text.endswith(';_PEND(;')
        commands = text[:-1].split(';')
        labels = {value.partition('(')[2].casefold() for value in commands if value.startswith('_ZZ')}
        pending = []
        selected = None
        speaker = None
        counts = Counter()
        for index, command in enumerate(commands):
            opcode, separator, args = command.partition('(')
            assert opcode.startswith('_') and (separator or opcode in ('_NLYB', '_VCLR', '_ASCL')), (name, index, opcode)
            if opcode.startswith('_ZM'):
                assert re.fullmatch('_ZM[0-9a-f]+', opcode) and args and not args.isascii()
                opcode = '_ZM'
                if speaker and speaker[0] + 1 != index:
                    deferred.append([name, *speaker, index])
                speaker = None
            if opcode == '_MTLK':
                assert not speaker and re.fullmatch('1,【.+】', args), (name, index, args)
                speaker = (index, args[3:-1])
            if opcode == '_SELR':
                slot, label = args.split(',', 1)
                assert int(slot) == len(pending) and label and selected is None
                pending.append([index, label])
            if opcode == '_SELD':
                assert pending and selected is None
                selected = [index, args]
            if opcode == '_GOTS' and selected:
                variable, *targets = args.split(',')
                assert variable == selected[1].split(',')[0] and len(targets) == len(pending)
                assert all(target.casefold() in labels for target in targets)
                choices.append(dict(script=name, select=selected, jump=index, items=[[*item, target] for item, target in zip(pending, targets)]))
                selected, pending = None, []
            if opcode in ('_MTLK', '_SELR', '_SELD', '_ZM', '_MSAD', '_WTKY'):
                counts[opcode] += 1
                digest.update(f'{name}\t{index}\t{command}\n'.encode('utf8'))
            if opcode in ('_ZM', '_MSAD'):
                counts.update(re.findall(r'@\w[0-9]*', args))
                if opcode == '_MSAD' and not args:
                    counts['empty_append'] += 1
        assert not pending and selected is None
        if speaker:
            orphan.append([name, *speaker])
        assert name not in script_counts
        script_counts[name] = counts
        totals.update(counts)
    assert len(choices) == totals['_SELD']
    assert sum(len(group['items']) for group in choices) == totals['_SELR']
    return dict(totals=totals, scripts=script_counts, choices=choices, deferred=deferred, orphan=orphan, field_sha256=digest.hexdigest())


def check_pool(path):
    index, raw, *other = read_archive(path)
    offsets = [entry[0] for entry in struct.iter_unpack('>I', index)]
    assert len(other) == 10 and offsets[-3:] == [len(raw), len(raw), 0xffffffff]
    boundaries = offsets[:-2]
    rows = [raw[start:stop].decode('cp932') for start, stop in zip(boundaries, boundaries[1:])]
    assert boundaries[0] == 0 and all(row.endswith('\r\n') for row in rows)
    return dict(entries=len(rows), size=len(raw), index_words=len(offsets), sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser(description='核对大正メビウスライン 大全两个 MRG 包中的文本与分支引用')
    parser.add_argument('directory', type=Path, nargs='?', default=Path(__file__).parent)
    parser.add_argument('--details', action='store_true', help='输出逐脚本计数、选项与跳转明细')
    args = parser.parse_args()
    if not __debug__:
        parser.error('请勿关闭断言')
    report = {}
    for filename in ('allscr_1st.mrg', 'allscr.mrg'):
        result = inspect_scripts(args.directory / filename)
        if not args.details:
            result['scripts'] = len(result['scripts'])
            result['choices'] = len(result['choices'])
        report[filename] = result
    if (args.directory / 'script_text.mrg').is_file():
        report['script_text.mrg'] = check_pool(args.directory / 'script_text.mrg')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
