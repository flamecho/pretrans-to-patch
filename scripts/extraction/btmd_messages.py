"""Read BTMD v100 messages without modifying names or control codes."""
import struct


def read_messages(data):
    if len(data) < 14:
        raise ValueError('Truncated BTMD header')
    magic, version, count, size = struct.unpack_from('<4sHII', data)
    base = 14 + count * 4
    if (magic, version) != (b'BTMD', 100) or base + size != len(data):
        raise ValueError('Unsupported BTMD header or size')
    offsets = struct.unpack_from(f'<{count}I', data, 14) + (size,)
    if offsets[0] != 0:
        raise ValueError('Unaccounted bytes before first record')
    for number, (start, end) in enumerate(zip(offsets, offsets[1:])):
        position = base + start
        if not start + 4 <= end <= size:
            raise ValueError(('Invalid record range', number))
        length = struct.unpack_from('<I', data, position)[0]
        if start + 4 + length != end:
            raise ValueError(('Invalid record length', number))
        body = bytes(value ^ 255 for value in data[position+4:base+end])
        yield number, position, body.decode('cp932')
