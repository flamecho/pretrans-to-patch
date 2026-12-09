"""Guarded little-endian UTF-8-key UF codec; no game resources or title defaults.

Only contiguous high-nibble-first 4bpp glyph payloads, 8-byte glyph records,
8-pixel row alignment, half-open u32 ranges and one complete index mapping.
Unknown header/prefix/footer bytes are preserved. Prove source roundtrip before
using this writer; it is not a codec for arbitrary .ffu files or FU big endian.
"""
from dataclasses import dataclass
import struct


@dataclass
class Font:
    header: bytes
    prefix: bytes
    footer: bytes
    glyphs: list
    mapping: dict


def utf8key(char):
    if len(char) != 1:
        raise ValueError("expected one Unicode character")
    key = int.from_bytes(char.encode("utf-8"), "big")
    if key > 0xffffffff:
        raise ValueError("key does not fit the native u32 range")
    return key


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def read_font(data):
    data = bytes(data)
    _require(len(data) >= 104 and data[:2] == b"UF", "unsupported font signature")
    nr = struct.unpack_from("<H", data, 2)[0]
    count = struct.unpack_from("<I", data, 4)[0]
    end, ranges, table, pixels = struct.unpack_from("<4I", data, 16)
    _require(104 <= ranges <= table <= pixels <= end <= len(data), "invalid extents")
    _require(table == ranges + nr * 12 and pixels == table + count * 8, "unsupported tables")
    glyphs, cursor = [], 0
    for index in range(count):
        width, height, length, offset = struct.unpack_from("<BBHI", data, table + index * 8)
        _require(width > 0 and height > 0, "zero-sized glyph record")
        _require(length == (width + 7)//8 * 4 * height, "unsupported pixel extent")
        _require(offset == cursor and pixels + cursor + length <= end,
                 "noncontiguous or out-of-bounds payload")
        glyphs.append((width, height, data[pixels + cursor:pixels + cursor + length]))
        cursor += length
    _require(pixels + cursor == end, "unexpected pixel tail")
    mapping, previous = {}, 0
    for pos in range(ranges, table, 12):
        start, stop, first = struct.unpack_from("<III", data, pos)
        _require(previous <= start < stop and first + stop-start <= count, "invalid range")
        previous = stop
        mapping.update((key, first + key-start) for key in range(start, stop))
    _require(len(mapping) == count and set(mapping.values()) == set(range(count)),
             "mapping aliases, missing or unused indices")
    return Font(data[:32], data[32:ranges], data[end:], glyphs, mapping)


def write_font(font):
    _require(len(font.header) == 32 and font.header[:2] == b"UF", "unsupported header")
    _require(32 + len(font.prefix) >= 104, "missing native prefix/palette")
    count = len(font.glyphs)
    _require(len(font.mapping) == count and set(font.mapping.values()) == set(range(count)),
             "mapping must cover glyphs exactly once")
    ranges = []
    for code, index in sorted(font.mapping.items()):
        _require(isinstance(code, int) and 0 <= code < 0xffffffff, "invalid u32 key")
        if ranges and code == ranges[-1][1] and index == ranges[-1][2] + code-ranges[-1][0]:
            ranges[-1][1] += 1
        else:
            ranges.append([code, code+1, index])
    _require(len(ranges) <= 65535, "native range-count overflow")
    records, payload = bytearray(), bytearray()
    for width, height, data in font.glyphs:
        _require(0 < width <= 255 and 0 < height <= 255, "dimensions exceed u8")
        _require(len(data) == (width + 7)//8 * 4 * height, "payload size mismatch")
        records.extend(struct.pack("<BBHI", width, height, len(data), len(payload)))
        payload.extend(data)
    range_bytes = b"".join(struct.pack("<III", *r) for r in ranges)
    r = 32 + len(font.prefix)
    t = r + len(range_bytes)
    p = t + len(records)
    end = p + len(payload)
    header = bytearray(font.header)
    struct.pack_into("<H", header, 2, len(ranges))
    struct.pack_into("<I", header, 4, count)
    struct.pack_into("<4I", header, 16, end, r, t, p)
    output = b"".join((header, font.prefix, range_bytes, records, payload, font.footer))
    read_font(output)
    return output
