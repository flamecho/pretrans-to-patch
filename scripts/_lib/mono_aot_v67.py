"""Bounded readers for the observed Mono AOT v67 compressed-value subset.

Callers must establish the assembly/version and supply exact enclosing extents.
This module does not locate tables, resolve GOT semantics, or write an assembly.
"""
from __future__ import annotations

import struct


def _bounds(data, position, limit):
    limit = len(data) if limit is None else limit
    if not isinstance(position, int) or not isinstance(limit, int) or not 0 <= position <= limit <= len(data):
        raise ValueError('Invalid enclosing byte extent')
    return limit


def decode_value(data, position=0, *, limit=None):
    """Return (value, next_position), including the 0xff signed-i32 form."""
    limit = _bounds(data, position, limit)
    if position == limit:
        raise ValueError('Truncated compressed value')
    first = data[position]
    width = 1 if first < 0x80 else 2 if first < 0xc0 else 4 if first < 0xe0 else 5 if first == 0xff else 0
    if not width:
        raise ValueError('Unsupported compressed-value prefix')
    end = position + width
    if end > limit:
        raise ValueError('Compressed value crosses enclosing extent')
    if width == 1:
        value = first
    elif width == 2:
        value = ((first & 0x3f) << 8) | data[position + 1]
    elif width == 4:
        value = ((first & 0x1f) << 24) | int.from_bytes(data[position + 1:end], 'big')
    else:
        value = int.from_bytes(data[position + 1:end], 'big', signed=True)
    return value, end


def encode_value(value, *, width=None):
    """Encode into a specified existing width, refusing overflow/growth."""
    if not isinstance(value, int):
        raise ValueError('Expected an integer')
    if width is None:
        width = 5 if value < 0 or value >= 0x20000000 else 1 if value < 0x80 else 2 if value < 0x4000 else 4
    if width == 5:
        if not -(1 << 31) <= value < (1 << 31):
            raise ValueError('Signed value does not fit')
        return b'\xff' + value.to_bytes(4, 'big', signed=True)
    capacities = {1: 0x80, 2: 0x4000, 4: 0x20000000}
    if width not in capacities or not 0 <= value < capacities[width]:
        raise ValueError('Value does not fit the declared compressed extent')
    mask = {1: 0, 2: 0x8000, 4: 0xc0000000}[width]
    return (value | mask).to_bytes(width, 'big')


def read_offset_table(data, position, *, limit, max_count=1_000_000):
    """Read the proven four-u32/group-index/delta form, without scanning."""
    limit = _bounds(data, position, limit)
    if position + 16 > limit or not isinstance(max_count, int) or max_count < 0:
        raise ValueError('Invalid offset-table header/limit')
    count, group_size, groups, index_size = struct.unpack_from('<4I', data, position)
    if count > max_count or not group_size or groups != (count + group_size - 1) // group_size or index_size not in (2, 4):
        raise ValueError('Unsupported or excessive offset-table geometry')
    base = position + 16 + groups * index_size
    if base > limit:
        raise ValueError('Offset-table indices cross the enclosing extent')
    offsets, consumed = [], []
    for group in range(groups):
        index_position = position + 16 + group * index_size
        relative = int.from_bytes(data[index_position:index_position + index_size], 'little')
        cursor = base + relative
        if cursor >= limit:
            raise ValueError('Group index outside enclosing extent')
        start = cursor
        value, cursor = decode_value(data, cursor, limit=limit)
        if not 0 <= value <= 0xffffffff:
            raise ValueError('Invalid absolute offset')
        offsets.append(value)
        for _ in range(1, min(group_size, count - group * group_size)):
            delta, cursor = decode_value(data, cursor, limit=limit)
            value += delta
            if not 0 <= value <= 0xffffffff:
                raise ValueError('Accumulated offset outside u32 range')
            offsets.append(value)
        consumed.append((start, cursor))
    spans = sorted(consumed)
    if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise ValueError('Overlapping compressed groups are outside this reader contract')
    return {'count': count, 'group_size': group_size, 'groups': groups,
            'index_size': index_size, 'offsets': offsets, 'consumed_group_spans': consumed}
