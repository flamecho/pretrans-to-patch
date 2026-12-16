"""Guarded little-endian Utage AdvImportBook cell edits, standard library only.

Supported subset: 28-byte Unity object prefix, aligned UTF-8 strings, row grids,
UTF-16 text_length, and equal-length index/expansion-cache lists per sheet.
The caller must prove this serialization and the active language consumer.
This module never discovers visible fields or edits expansion caches.
"""
from __future__ import annotations

import hashlib
import struct


def _need(condition, message):
    if not condition:
        raise ValueError(message)


def utf16_length(value):
    return len(value.encode("utf-16-le")) // 2


def encode_string(value):
    data = value.encode("utf-8")
    return struct.pack("<I", len(data)) + data + bytes(-len(data) % 4)


class Reader:
    def __init__(self, raw):
        self.raw = raw
        self.pos = 0
        self.strings = []

    def u32(self):
        _need(self.pos + 4 <= len(self.raw), "Truncated u32")
        value, = struct.unpack_from("<I", self.raw, self.pos)
        self.pos += 4
        return value

    def string(self):
        start = self.pos
        length = self.u32()
        end = self.pos + length
        aligned_end = (end + 3) & ~3
        _need(aligned_end <= len(self.raw), "Truncated string or padding")
        value = self.raw[self.pos:end].decode("utf-8")
        _need(not any(self.raw[end:aligned_end]), "Nonzero string padding")
        self.pos = aligned_end
        self.strings.append(dict(start=start, end=aligned_end, value=value))
        return value

    def cells(self):
        count = self.u32()
        _need(count < 1000, "Unsupported cell count")
        return [self.string() for _ in range(count)]


def _parse(raw, strict_lengths):
    r = Reader(raw)
    header = [r.u32() for _ in range(7)]
    name = r.string()
    version = r.u32()
    count = r.u32()
    _need(count < 1000, "Unsupported sheet count")
    sheets = []
    mismatches = []
    for sheet_index in range(count):
        nr = r.u32()
        _need(nr < 100000, "Unsupported row count")
        rows = []
        for _ in range(nr):
            index = r.u32()
            cell_start = len(r.strings)
            cells = r.cells()
            spans = r.strings[cell_start:]
            rows.append(dict(index=index, cells=cells, spans=spans,
                             empty=r.u32(), comment=r.u32()))
        sheet_name = r.string()
        kind = r.u32()
        length_offset = r.pos
        text_length = r.u32()
        header_row = r.u32()
        cache_start = r.pos
        ni = r.u32()
        _need(ni < 100000, "Unsupported cache index count")
        indices = [r.u32() for _ in range(ni)]
        nc = r.u32()
        _need(nc == ni, "Unproved cache/index relationship")
        cache = [r.cells() for _ in range(nc)]
        measured = sum(utf16_length(cell) for row in rows for cell in row["cells"])
        if text_length != measured:
            _need(not strict_lengths,
                  "StringGrid.text_length is not the UTF-16 sum of all row cells")
            mismatches.append(dict(sheet_index=sheet_index, sheet=sheet_name,
                                   offset=length_offset, declared=text_length,
                                   measured=measured, delta=measured - text_length))
        _need(not rows or header_row < nr, "Header row outside grid")
        sheets.append(dict(name=sheet_name, type=kind, rows=rows,
                           text_length=text_length, length_offset=length_offset,
                           header_row=header_row, indices=indices, cache=cache,
                           cache_bytes=raw[cache_start:r.pos]))
    _need(r.pos == len(raw), f"Unclassified object tail: {len(raw) - r.pos} bytes")
    return dict(header=header, name=name, version=version, sheets=sheets), mismatches


def parse(raw):
    """Parse the whole object, refusing unclassified tails and bad UTF-16 sums."""
    return _parse(raw, strict_lengths=True)[0]


def diagnose(raw):
    """Read cells despite stale aggregate lengths; never authorize cell edits.

    All encoding, alignment, dimensions, cache and EOF checks remain strict.
    The returned mismatches must accompany any downstream diagnostic result.
    """
    book, mismatches = _parse(raw, strict_lengths=False)
    return dict(book=book, length_mismatches=mismatches, bytes_consumed=len(raw))


def _replace(raw, spans):
    cursor = 0
    output_cursor = 0
    pieces = []
    inverse = []
    for start, stop, expected, replacement in sorted(spans):
        _need(cursor <= start <= stop <= len(raw), "Overlapping/out-of-range edit")
        _need(raw[start:stop] == expected, "Source bytes differ")
        gap = raw[cursor:start]
        pieces.extend((gap, replacement))
        output_cursor += len(gap)
        inverse.append((output_cursor, output_cursor + len(replacement),
                        replacement, expected))
        output_cursor += len(replacement)
        cursor = stop
    pieces.append(raw[cursor:])
    return b"".join(pieces), inverse


def _semantic(book):
    return dict(header=book["header"], name=book["name"], version=book["version"],
                sheets=[dict(name=s["name"], type=s["type"], text_length=s["text_length"],
                             header_row=s["header_row"], indices=s["indices"],
                             cache_bytes=s["cache_bytes"],
                             rows=[{k: (list(v) if k == "cells" else v)
                                    for k, v in row.items() if k != "spans"}
                                   for row in s["rows"]])
                        for s in book["sheets"]])


def patch_cells(raw, edits):
    """Return (bytes, proof) for {(sheet,row,column): (exact_source,target)}.

    Row numbers are physical grid positions, including headers/comments. The
    adapter determines eligibility; macros and nontext columns are its concern.
    """
    book = parse(raw)
    expected = _semantic(book)
    spans = []
    changed = 0
    for key, (source, target) in edits.items():
        si, ri, ci = key
        _need(all(isinstance(x, int) and x >= 0 for x in key), "Invalid cell selector")
        try:
            row = book["sheets"][si]["rows"][ri]
            actual = row["cells"][ci]
            span = row["spans"][ci]
        except IndexError as error:
            raise ValueError(f"Cell selector outside book: {key}") from error
        _need(source == actual, f"Cell source mismatch: {key}")
        if source == target:
            continue
        expected["sheets"][si]["rows"][ri]["cells"][ci] = target
        expected["sheets"][si]["text_length"] += utf16_length(target) - utf16_length(source)
        spans.append((span["start"], span["end"], raw[span["start"]:span["end"]],
                      encode_string(target)))
        changed += 1
    for si, sheet in enumerate(book["sheets"]):
        length = expected["sheets"][si]["text_length"]
        if length != sheet["text_length"]:
            start = sheet["length_offset"]
            spans.append((start, start + 4, struct.pack("<I", sheet["text_length"]),
                          struct.pack("<I", length)))
    output, inverse = _replace(raw, spans)
    restored, _ = _replace(output, inverse)
    _need(restored == raw, "Inverse edits did not reproduce source")
    _need(_semantic(parse(output)) == expected, "Unapproved semantic difference")
    return output, dict(cells_changed=changed, source_sha256=hashlib.sha256(raw).hexdigest(),
                        output_sha256=hashlib.sha256(output).hexdigest(),
                        exact_inverse=True, cache_bytes_unchanged=True,
                        utf16_lengths_verified=True)
