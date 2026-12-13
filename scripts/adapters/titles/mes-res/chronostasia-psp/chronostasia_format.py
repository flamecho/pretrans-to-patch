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
    if len(data) < 4:
        raise ValueError('Truncated MES archive')
    count = struct.unpack_from('<I', data)[0]
    name_base = 4 + 8 * count
    if not count or name_base + count * 64 > len(data):
        raise ValueError('MES archive table outside source')
    entries = []
    for index in range(count):
        offset, size = struct.unpack_from('<II', data, 4 + 8 * index)
        name = data[name_base + index * 64:name_base + index * 64 + 48].split(b'\x00')[0].decode('ascii')
        if not (name_base + count * 64 <= offset <= len(data) and offset + size <= len(data)):
            raise ValueError('Unsupported or malformed source structure')
        entries.append((name, offset, size))
    return entries

def read_cached_archive_index(data):
    if len(data) < 4:
        raise ValueError('Truncated cached archive index')
    count = struct.unpack_from('<I', data)[0]
    if not len(data) == 4 + count * 64:
        raise ValueError('Unsupported or malformed source structure')
    entries = []
    for index in range(count):
        position = 4 + index * 64
        name = data[position:position + 56].split(b'\x00')[0].decode('ascii')
        offset, size = struct.unpack_from('<II', data, position + 56)
        entries.append((name, offset, size))
    return entries

def parse_mes(data):
    if len(data) < 13:
        raise ValueError('Truncated MES script')
    count = struct.unpack_from('<I', data)[0]
    code_base = 4 + count * 6
    if not count or code_base + 3 > len(data):
        raise ValueError('MES address table outside source')
    addresses = list(struct.unpack_from(f'<{count}I', data, 4))
    ids = list(struct.unpack_from(f'<{count}H', data, 4 + count * 4))
    if not addresses[0] == 3:
        raise ValueError('Unsupported or malformed source structure')
    if not data[code_base:code_base + 3] == b'q\x08\x00':
        raise ValueError('Unsupported or malformed source structure')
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
            if not end > text_start:
                raise ValueError('Unsupported or malformed source structure')
            if opcode >= 77:
                text = bytes((value + 32 & 255 for value in data[text_start:end - 1])).decode('cp932')
            else:
                text = data[text_start:end - 1].decode('cp932')
        else:
            if not opcode <= 112:
                raise ValueError((position, opcode))
            end = position + 9
        if not end <= len(data):
            raise ValueError('Unsupported or malformed source structure')
        commands.append(Command(position, end, opcode, data[position:end], text_start, text))
        position = end
    if not not any(data[position:]):
        raise ValueError((position, data[position:position + 30]))
    boundaries = {command.start - code_base for command in commands} | {3, position - code_base}
    for address in addresses:
        if not address & 2147483647 in boundaries:
            raise ValueError((hex(address), code_base))
    return {'count': count, 'code_base': code_base, 'addresses': addresses, 'ids': ids, 'commands': commands, 'end': position}

def read_res_archive(data):
    if len(data) < 36:
        raise ValueError('Truncated RES archive')
    if not struct.unpack_from('<I', data)[0] == len(data) - 4:
        raise ValueError('Unsupported or malformed source structure')
    entries = []
    position = 4
    while any(data[position:position + 24]):
        if position + 32 > len(data):
            raise ValueError('Truncated RES entry')
        name = data[position:position + 24].split(b'\x00')[0].decode('ascii')
        offset, size = struct.unpack_from('<II', data, position + 24)
        if not offset + size <= len(data) - 4:
            raise ValueError('Unsupported or malformed source structure')
        entries.append((name, offset + 4, size, position))
        position += 32
    if position + 24 > len(data):
        raise ValueError('Missing RES table terminator')
    if any(offset < position + 24 for _, offset, _, _ in entries):
        raise ValueError('RES member overlaps index')
    return entries
