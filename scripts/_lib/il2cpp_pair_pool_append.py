"""Same-index, append-only literals for a proved metadata29-pairs-256 layout.

Pure byte operations; no executable hooks, new literal IDs, files, or loaders.
Selecting this schema requires independent native/header evidence. Version 29
alone does not establish that a file has this layout or permits pool relocation.
"""
from __future__ import annotations

import hashlib
import struct

SCHEMA = "metadata29-pairs-256"


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def read(raw, *, schema):
    _need(schema == SCHEMA, "Select the independently proved paired-256 schema")
    _need(len(raw) >= 256, "Truncated metadata header")
    header = list(struct.unpack_from("<64I", raw))
    _need(header[:3] == [0xFAB11BAF, 29, 256], "Signature/version/header differs")
    ranges = []
    for index in range(2, 64, 2):
        offset, size = header[index:index + 2]
        _need(offset + size <= len(raw), "Section exceeds input")
        _need(not size or offset >= 256, "Section overlaps header")
        if size:
            ranges.append((offset, offset + size, index))
    ranges.sort()
    _need(all(a[1] <= b[0] for a, b in zip(ranges, ranges[1:])), "Section overlap")
    table, size, pool, pool_size = header[2:6]
    _need(size % 8 == 0 and table + size <= pool, "Unproved literal table/pool layout")
    rows = []
    for pos in range(table, table + size, 8):
        length, relative = struct.unpack_from("<II", raw, pos)
        _need(relative + length <= pool_size, "Literal exceeds declared pool")
        rows.append(raw[pool + relative:pool + relative + length].decode("utf-8"))
    return header, rows


def rewrite(raw, edits, *, schema):
    """Return bytes/proof; edits is {existing_index: (exact_source, target)}.

    Copy the original pool, append changed text, relocate that complete pool to
    aligned EOF, and edit only the two pool-header u32s and selected table rows.
    The old pool and all original gaps, tables and trailing bytes stay in place.
    """
    header, before = read(raw, schema=schema)
    selected = {}
    for index, pair in edits.items():
        _need(type(index) is int and 0 <= index < len(before), "Invalid literal index")
        _need(isinstance(pair, (tuple, list)) and len(pair) == 2, "Expected source/target pair")
        source, target = pair
        _need(isinstance(source, str) and isinstance(target, str), "Expected Unicode strings")
        _need(before[index] == source, f"Literal source mismatch: {index}")
        if source != target:
            selected[index] = target
    proof = dict(schema=schema, changed_indices=sorted(selected), literal_count=len(before),
                 same_indices=True, exact_inverse=True, new_literal_tokens=False,
                 original_sha256=hashlib.sha256(raw).hexdigest())
    if not selected:
        proof["output_sha256"] = proof["original_sha256"]
        return raw, proof
    table, _, pool, pool_size = header[2:6]
    new_pool = bytearray(raw[pool:pool + pool_size])
    output = bytearray(raw)
    for index, target in sorted(selected.items()):
        encoded = target.encode("utf-8")
        _need(len(encoded) <= 0xFFFFFFFF and len(new_pool) + len(encoded) <= 0xFFFFFFFF,
              "Pool or literal exceeds u32")
        struct.pack_into("<II", output, table + index * 8, len(encoded), len(new_pool))
        new_pool.extend(encoded)
    new_offset = (len(output) + 15) & ~15
    _need(new_offset + len(new_pool) <= 0xFFFFFFFF, "Metadata exceeds u32")
    output.extend(bytes(new_offset - len(output)))
    output.extend(new_pool)
    struct.pack_into("<II", output, 16, new_offset, len(new_pool))
    output = bytes(output)
    after_header, after = read(output, schema=schema)
    _need(after == [selected.get(i, value) for i, value in enumerate(before)], "Readback differs")
    _need(after_header[:4] == header[:4] and after_header[6:] == header[6:], "Other header fields changed")
    inverse = bytearray(output[:len(raw)])
    inverse[16:24] = raw[16:24]
    for index in selected:
        start = table + index * 8
        inverse[start:start + 8] = raw[start:start + 8]
    _need(bytes(inverse) == raw, "Original bytes outside selected rows/header changed")
    proof.update(output_sha256=hashlib.sha256(output).hexdigest(),
                 original_pool=[pool, pool_size], relocated_pool=[new_offset, len(new_pool)])
    return output, proof
