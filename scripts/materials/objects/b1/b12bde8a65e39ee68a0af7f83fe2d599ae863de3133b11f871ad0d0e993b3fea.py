"""Guarded Jewelic PSP UF type-5 nibble-RLE reader and sample writer.

Format and decode semantics come from this source's MIPS function 0xd12c8.
The eight native palette entries are used directly. No full font is built here.
"""
from dataclasses import dataclass
import struct

@dataclass
class Font:
    header: bytes
    prefix: bytes
    records: list
    mapping: dict
    footer: bytes

def read_font(blob):
    assert blob[:2] == b'UF' and blob[8] == 5
    range_count, count = struct.unpack_from('<HI', blob, 2)
    end, ranges, table, pixels = struct.unpack_from('<4I', blob, 16)
    assert 32 <= ranges <= table <= pixels <= end <= len(blob)
    assert table == ranges + range_count * 12
    assert pixels == table + count * 8
    mapping = {}
    previous = 0
    for offset in range(ranges, table, 12):
        first, stop, index = struct.unpack_from('<3I', blob, offset)
        assert previous <= first < stop and index + stop - first <= count
        previous = stop
        for code in range(first, stop):
            mapping[code] = index + code - first
    assert set(mapping.values()) == set(range(count))
    records = []
    cursor = 0
    for index in range(count):
        width, height, size, offset = struct.unpack_from('<BBHI', blob, table + index * 8)
        assert width > 0 and 0 < height <= 64 and (offset == cursor)
        length = size & 32767
        assert pixels + cursor + length <= end
        data = blob[pixels + cursor:pixels + cursor + length]
        records.append((width, height, size & 32768, data))
        cursor += length
    assert pixels + cursor == end
    return Font(blob[:32], blob[32:ranges], records, mapping, blob[end:])

def write_font(font):
    ranges = []
    for code, index in sorted(font.mapping.items()):
        if ranges and code == ranges[-1][1] and (index == ranges[-1][2] + code - ranges[-1][0]):
            ranges[-1][1] += 1
        else:
            ranges.append([code, code + 1, index])
    assert len(ranges) <= 65535
    table = bytearray()
    pixels = bytearray()
    for width, height, flags, data in font.records:
        assert flags in (0, 32768) and 0 < len(data) < 32768
        table.extend(struct.pack('<BBHI', width, height, len(data) | flags, len(pixels)))
        pixels.extend(data)
    range_data = b''.join((struct.pack('<3I', *row) for row in ranges))
    r = 32 + len(font.prefix)
    t = r + len(range_data)
    p = t + len(table)
    header = bytearray(font.header)
    struct.pack_into('<HI', header, 2, len(ranges), len(font.records))
    struct.pack_into('<4I', header, 16, p + len(pixels), r, t, p)
    return b''.join((header, font.prefix, range_data, table, pixels, font.footer))

def decode_record(record):
    width, height, flags, data = record
    nibbles = [part for byte in data for part in (byte >> 4, byte & 15)]
    cursor = 0
    output = bytearray()
    while len(output) < width * height:
        assert cursor < len(nibbles)
        token = nibbles[cursor]
        cursor += 1
        count = 1
        if token & 8:
            assert cursor + 3 <= len(nibbles)
            count = nibbles[cursor] * 256 + nibbles[cursor + 1] * 16 + nibbles[cursor + 2]
            cursor += 3
            assert count > 0
        assert len(output) + count <= width * height
        output.extend([token & 7] * count)
    assert cursor == len(nibbles) or (cursor + 1 == len(nibbles) and nibbles[-1] == 0)
    return bytes(output)

def encode_indices(values):
    nibbles = []
    position = 0
    while position < len(values):
        value = values[position]
        assert 0 <= value < 8
        stop = position + 1
        while stop < len(values) and values[stop] == value and (stop - position < 4095):
            stop += 1
        count = stop - position
        if count >= 4:
            nibbles.extend((value | 8, count >> 8, count >> 4 & 15, count & 15))
        else:
            nibbles.extend([value] * count)
        position = stop
    if len(nibbles) & 1:
        nibbles.append(0)
    return bytes((a << 4 | b for a, b in zip(nibbles[::2], nibbles[1::2])))

def palette(font, variant=0):
    assert len(font.prefix) == 1032 and font.prefix[:3] == b'\x03\x10\x01'
    start = 8 + variant * 16 * 4
    return [tuple(font.prefix[start + i * 4:start + i * 4 + 4]) for i in range(16)]

def image(font, character, variant=0):
    from PIL import Image
    code = int.from_bytes(character.encode('cp932'), 'big')
    record = font.records[font.mapping[code]]
    output = Image.new('RGBA', record[:2])
    colors = palette(font, variant)
    output.putdata([colors[index] for index in decode_record(record)])
    return output
