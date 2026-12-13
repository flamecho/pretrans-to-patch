import struct
from dataclasses import dataclass

@dataclass
class Command:
    start: int
    end: int
    opcode: int
    raw: bytes
    text_start: int | None
    text: str | None

def read_mes_archive(data):
    count = struct.unpack_from('<I', data)[0]
    name_base = 4 + 8 * count
    entries = []
    for index in range(count):
        offset, size = struct.unpack_from('<II', data, 4 + 8 * index)
        name = data[name_base + index * 64:name_base + index * 64 + 48].split(b'\x00')[0].decode('ascii')
        assert 0 < offset < len(data) and offset + size <= len(data)
        entries.append((name, offset, size))
    return entries

def read_cached_archive_index(data):
    count = struct.unpack_from('<I', data)[0]
    assert len(data) == 4 + count * 64
    entries = []
    for index in range(count):
        position = 4 + index * 64
        name = data[position:position + 56].split(b'\x00')[0].decode('ascii')
        offset, size = struct.unpack_from('<II', data, position + 56)
        entries.append((name, offset, size))
    return entries

def parse_mes(data):
    count = struct.unpack_from('<I', data)[0]
    code_base = 4 + count * 6
    addresses = list(struct.unpack_from(f'<{count}I', data, 4))
    ids = list(struct.unpack_from(f'<{count}H', data, 4 + count * 4))
    assert addresses[0] == 3
    assert data[code_base:code_base + 3] == b'q\x08\x00'
    commands = []
    position = code_base + 3
    while position < len(data) and data[position] != 0:
        opcode = data[position]
        text_start = None
        text = None
        if opcode < 42:
            end = position + 3
        elif opcode < 81:
            text_start = position + (2 if opcode < 50 else 1)
            end = data.find(b'\x00', text_start) + 1
            assert end > text_start
            if opcode >= 77:
                text = bytes((value + 32 & 255 for value in data[text_start:end - 1])).decode('cp932')
            else:
                text = data[text_start:end - 1].decode('cp932')
        else:
            assert opcode <= 112, (position, opcode)
            end = position + 9
        assert end <= len(data)
        commands.append(Command(position, end, opcode, data[position:end], text_start, text))
        position = end
    assert not any(data[position:]), (position, data[position:position + 30])
    boundaries = {command.start - code_base for command in commands} | {3, position - code_base}
    for address in addresses:
        assert address & 2147483647 in boundaries, (hex(address), code_base)
    return {'count': count, 'code_base': code_base, 'addresses': addresses, 'ids': ids, 'commands': commands, 'end': position}

def read_res_archive(data):
    assert struct.unpack_from('<I', data)[0] == len(data) - 4
    entries = []
    position = 4
    while any(data[position:position + 24]):
        name = data[position:position + 24].split(b'\x00')[0].decode('ascii')
        offset, size = struct.unpack_from('<II', data, position + 24)
        assert offset + size <= len(data) - 4
        entries.append((name, offset + 4, size, position))
        position += 32
    return entries
