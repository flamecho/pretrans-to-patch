"""Strict read-only adapter for a proved inline AMF3 embedded DAT index.

Supports a BE-u32 absolute index offset followed by raw-DEFLATE AMF3 dynamic
object, inline UTF-8 keys and inline dense [offset, stored_size] integer arrays.
Rejects references, alternative traits, negative extents and incomplete input.
The caller establishes the native format and each member's compression policy.
"""
import struct
import zlib


def inflate_exact(blob):
    decoder = zlib.decompressobj(-15)
    result = decoder.decompress(blob) + decoder.flush()
    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("Incomplete or trailing raw-DEFLATE data")
    return result


def read_index(raw):
    if len(raw) < 5:
        raise ValueError("Truncated DAT")
    index_at = struct.unpack_from(">I", raw)[0]
    if not 4 <= index_at < len(raw):
        raise ValueError("Invalid absolute index offset")
    index = inflate_exact(raw[index_at:])
    if index[:3] != b"\x0a\x0b\x01":
        raise ValueError("Unsupported AMF3 object/traits")
    at = 3

    def u29():
        nonlocal at
        value = 0
        for i in range(4):
            if at >= len(index):
                raise ValueError("Truncated AMF3 integer")
            byte = index[at]
            at += 1
            if i == 3:
                return (value << 8) | byte
            value = (value << 7) | (byte & 127)
            if not byte & 128:
                return value
        raise ValueError("Invalid AMF3 integer")

    entries = {}
    while True:
        length = u29()
        if not length & 1:
            raise ValueError("AMF3 string references unsupported")
        length >>= 1
        if not length:
            break
        if at + length > len(index):
            raise ValueError("Truncated AMF3 key")
        name = index[at:at + length].decode("utf-8", "strict")
        at += length
        if name in entries or index[at:at + 3] != b"\x09\x05\x01":
            raise ValueError("Duplicate key or unsupported AMF3 array")
        at += 3
        values = []
        for _ in range(2):
            if at >= len(index) or index[at] != 4:
                raise ValueError("AMF3 extent must be integer")
            at += 1
            value = u29()
            value = value - (1 << 29) if value & (1 << 28) else value
            if value < 0:
                raise ValueError("Negative DAT extent")
            values.append(value)
        entries[name] = tuple(values)
    if at != len(index):
        raise ValueError("Trailing AMF3 index bytes")
    cursor = 4
    for name, (offset, size) in sorted(entries.items(), key=lambda item: item[1][0]):
        if offset != cursor or size <= 0 or offset + size > index_at:
            raise ValueError(f"DAT members do not exactly partition payload: {name!r}")
        cursor += size
    if cursor != index_at:
        raise ValueError("Unclassified DAT payload tail")
    return index_at, index, entries
