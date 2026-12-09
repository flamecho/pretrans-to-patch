"""Guarded IL2CPP literal-table rewrites for two explicitly selected layouts.

metadata31-pairs: 256-byte header; (length,offset) literal records.
metadata39-triples: 380-byte header; n+1 literal offsets; section triples.
Version alone is not enough to select a schema. Prove the complete header and
native literal consumer first. No executable/method/type tables are rewritten.
"""
from __future__ import annotations

import hashlib
import struct

SCHEMAS = {
    "metadata31-pairs": (31, 64, 2, 4),
    "metadata39-triples": (39, 95, 3, 5),
}


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def _header(raw, schema):
    _need(schema in SCHEMAS, "Select an explicitly proved schema")
    version, count, stride, data_index = SCHEMAS[schema]
    _need(len(raw) >= count * 4, "Truncated metadata header")
    header = list(struct.unpack_from(f"<{count}I", raw))
    _need(header[:2] == [0xFAB11BAF, version], "Metadata signature/version differs")
    _need(header[2] == count * 4, "Literal table does not follow selected header")
    for index in range(2, count, stride):
        offset, size = header[index:index + 2]
        _need(offset + size <= len(raw), "Section extends past metadata file")
        _need(not size or offset >= count * 4, "Section overlaps header")
    start, length = header[data_index:data_index + 2]
    end = (start + length + 3) & ~3
    _need(end <= len(raw), "Missing literal data padding")
    _need(not any(raw[start + length:end]), "Nonzero literal data padding")
    table, table_size = header[2:4]
    _need(table + table_size <= start, "Literal table/data overlap")
    for index in range(2, count, stride):
        if index == data_index:
            continue
        offset, size = header[index:index + 2]
        _need(not size or offset + size <= start or offset >= end,
              "Another section overlaps literal data")
    return header, stride, data_index, end


def read(raw, schema):
    header, stride, di, _ = _header(raw, schema)
    table, size = header[2:4]
    start, length = header[di:di + 2]
    records = []
    if stride == 2:
        _need(size % 8 == 0, "Invalid length/offset literal table")
        for i in range(size // 8):
            n, offset = struct.unpack_from("<II", raw, table + 8 * i)
            _need(offset + n <= length, "Literal extends past data section")
            records.append(raw[start + offset:start + offset + n].decode("utf-8"))
    else:
        _need(size % 4 == 0 and size >= 4, "Invalid literal offset table")
        offsets = struct.unpack_from(f"<{size // 4}I", raw, table)
        _need(header[4] == len(offsets) and header[7] == len(offsets) - 1,
              "Unproved offset/literal count relationship")
        _need(offsets[0] == 0 and offsets[-1] == length, "Invalid terminal literal offsets")
        _need(all(a <= b for a, b in zip(offsets, offsets[1:])), "Unsorted offsets")
        records = [raw[start + a:start + b].decode("utf-8")
                   for a, b in zip(offsets, offsets[1:])]
    return records


def rewrite(raw, edits, *, schema):
    """edits maps literal index to (exact_source, target); returns bytes and proof."""
    header, stride, di, old_end = _header(raw, schema)
    before = read(raw, schema)
    targets = list(before)
    for index, (source, target) in edits.items():
        _need(isinstance(index, int) and 0 <= index < len(before), "Invalid literal index")
        _need(before[index] == source, f"Literal source mismatch: {index}")
        targets[index] = target
    if targets == before:
        return raw, dict(changed_literals=[], offset_shift=0,
                         nonliteral_sections_identical=True,
                         source_sha256=hashlib.sha256(raw).hexdigest(),
                         target_sha256=hashlib.sha256(raw).hexdigest())
    start, _ = header[di:di + 2]
    payloads = [s.encode("utf-8") for s in targets]
    offsets = [0]
    for data in payloads:
        offsets.append(offsets[-1] + len(data))
    payload = b"".join(payloads)
    padded = payload + bytes(-len(payload) % 4)
    shift = len(padded) - (old_end - start)
    output = bytearray(raw[:start] + padded + raw[old_end:])
    new_header = list(header)
    new_header[di + 1] = len(payload)
    for index in range(2, len(header), stride):
        if index != di and header[index] >= old_end:
            new_header[index] += shift
    struct.pack_into(f"<{len(header)}I", output, 0, *new_header)
    if stride == 2:
        for i, data in enumerate(payloads):
            struct.pack_into("<II", output, new_header[2] + 8 * i, len(data), offsets[i])
    else:
        struct.pack_into(f"<{len(offsets)}I", output, new_header[2], *offsets)
    _need(read(output, schema) == targets, "Literal readback differs")
    for index in range(2, len(header), stride):
        if index in (2, di):
            continue
        offset, size = header[index:index + 2]
        new_offset = new_header[index]
        _need(raw[offset:offset + size] == output[new_offset:new_offset + size],
              f"Nonliteral section changed: {index}")
        _need(header[index + 1:index + stride] == new_header[index + 1:index + stride],
              "Non-offset section fields changed")
    # Also prove unclassified gaps/trailing bytes survive exactly.
    table_end = header[2] + header[3]
    _need(raw[table_end:start] == output[table_end:start], "Pre-data gap changed")
    _need(raw[old_end:] == output[start + len(padded):], "Post-data bytes changed")
    output = bytes(output)
    return output, dict(changed_literals=[i for i, (a, b) in enumerate(zip(before, targets)) if a != b],
                        offset_shift=shift, nonliteral_sections_identical=True,
                        source_sha256=hashlib.sha256(raw).hexdigest(),
                        target_sha256=hashlib.sha256(output).hexdigest())
