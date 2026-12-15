"""Read the lesson download edition's compiled YU-RIS scripts without running the game."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from struct import unpack_from, iter_unpack
import zlib


PACKAGE = '49a76d5176736392fd064352402a27eda79fe5c7cdf58eebd79c5b47ab9bb239'


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def unpack(path):
    raw = Path(path).read_bytes()
    check(sha256(raw).hexdigest() == PACKAGE, 'ysbin edition mismatch')
    magic, version, count, start = unpack_from('<4sIII', raw)
    check((magic, version, count, start) == (b'YPF\0', 500, 240, 10804), 'YPF header')
    mask = raw[37] ^ ord('y')
    pos = 32
    items = {}
    ranges = []
    for index in range(count):
        end = pos + 5 + {237: 18, 236: 13, 240: 15}[raw[pos + 4]]
        name = bytes(char ^ mask for char in raw[pos + 5:end]).decode('ascii')
        check(name.startswith('ysbin\\') and name.endswith('.ybn'), name)
        key = name[6:-4]
        kind, flag, size, packed, offset, checksum = unpack_from('<BBIIQI', raw, end)
        check(not kind and flag in (0, 1) and key not in items, name)
        part = raw[offset:offset + packed]
        if flag:
            stream = zlib.decompressobj()
            part = stream.decompress(part) + stream.flush()
            check(stream.eof and not stream.unused_data, name)
        check(len(part) == size, name)
        items[key] = part
        ranges.append((offset, offset + packed + 4))
        pos = end + 22
    check(pos == start, 'directory end')
    for offset, end in sorted(ranges):
        check(offset == pos, (pos, offset))
        pos = end
    check(pos == len(raw), 'package end')
    return items


def paths(data):
    count = unpack_from('<I', data, 8)[0]
    pos = 12
    result = {}
    for index in range(count):
        number, size = unpack_from('<II', data, pos)
        check(number == index, number)
        pos += 8
        name = data[pos:pos + size].decode('cp932')
        result[index] = (name, unpack_from('<5I', data, pos + size))
        pos += size + 20
    check(pos == len(data), 'YSTL')
    return result


def commands(data):
    pos = 16
    names = []
    for index in range(unpack_from('<I', data, 8)[0]):
        end = data.index(0, pos)
        names.append(data[pos:end].decode('ascii'))
        pos = end + 2
        for parameter in range(data[end + 1]):
            pos = data.index(0, pos) + 3
    return names, data[pos:]


def read_script(data, mask):
    magic, version, count, code_size, arg_size, expr_size, line_size, reserved = unpack_from('<4s7I', data)
    check(magic == b'YSTB' and version == 555 and code_size == count * 4 == line_size and not reserved, 'YSTB')
    pos = 32
    sections = []
    for size in (code_size, arg_size, expr_size, line_size):
        sections.append(bytes(value ^ mask[index % 4] for index, value in enumerate(data[pos:pos + size])))
        pos += size
    check(pos == len(data), 'YSTB size')
    code, args, expr, lines = sections
    cursor = 0
    result = []
    for index, (opcode, argc, param) in enumerate(iter_unpack('<BBH', code)):
        fields = []
        for field in range(argc):
            keyword, kind, assign, size, offset = unpack_from('<HBBII', args, cursor)
            if opcode in (11, 44, 55) and field:
                check(not kind and size <= count and offset <= len(expr), (index, field, size, offset))
                value = size
            else:
                check(offset + size <= len(expr), (index, field, offset, size))
                value = expr[offset:offset + size]
            fields.append((keyword, kind, assign, offset, value))
            cursor += 12
        result.append((opcode, param, unpack_from('<I', lines, 4 * index)[0], fields))
    check(cursor == arg_size, 'arguments')
    return result


def read(path):
    files = unpack(path)
    source = paths(files['yst_list'])
    blocks = {int(name[3:]): data for name, data in files.items() if data[:4] == b'YSTB'}
    starts = Counter()
    for data in blocks.values():
        code_size, arg_size = unpack_from('<II', data, 12)
        if arg_size:
            starts[data[40 + code_size:44 + code_size]] += 1
    check(len(starts) == 1, 'first expression offset')
    mask = next(iter(starts))
    return source, {num: read_script(data, mask) for num, data in sorted(blocks.items())}
