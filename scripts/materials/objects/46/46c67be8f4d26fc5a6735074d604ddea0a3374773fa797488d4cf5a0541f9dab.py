"""Strict Utage string-span edits, retaining all unknown and nontext bytes."""
import hashlib
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT
from story_intake.book_contract import parse as parse_book

def read_string(raw, start):
    length, = struct.unpack_from('<I', raw, start)
    stop = start + 4 + length + 3 & ~3
    if stop > len(raw):
        raise ValueError('String past object boundary')
    value = raw[start + 4:start + 4 + length].decode('utf8')
    if any(raw[start + 4 + length:stop]):
        raise ValueError('Nonzero string padding')
    return (value, stop)

def encoded(value):
    b = value.encode('utf8')
    return struct.pack('<I', len(b)) + b + b'\x00' * (-len(b) % 4)

def slots(raw):
    """Yield (sheet,row,column), source string, and its exact serialized span."""
    name, p = read_string(raw, 28)
    version, count = struct.unpack_from('<II', raw, p)
    p += 8
    if count > 200:
        raise ValueError('Unexpected sheet count')
    output = {}
    details = []
    for s in range(count):
        nr, = struct.unpack_from('<I', raw, p)
        p += 4
        headers = None
        for r in range(nr):
            index, nc = struct.unpack_from('<II', raw, p)
            p += 8
            cells = []
            for c in range(nc):
                v, end = read_string(raw, p)
                output[s, r, c] = (v, p, end)
                cells.append(v)
                p = end
            empty, comment = struct.unpack_from('<II', raw, p)
            p += 8
            if r == 0:
                headers = cells
        sheet_name, p = read_string(raw, p)
        kind, text_length, header_row = struct.unpack_from('<III', raw, p)
        scalar_offset = p
        p += 12
        cache_start = p
        ni, = struct.unpack_from('<I', raw, p)
        p += 4
        indices = struct.unpack_from(f'<{ni}I', raw, p)
        p += ni * 4
        nc, = struct.unpack_from('<I', raw, p)
        p += 4
        assert nc == ni
        for _ in range(nc):
            ncc, = struct.unpack_from('<I', raw, p)
            p += 4
            for _ in range(ncc):
                _, p = read_string(raw, p)
        details.append(dict(sheet=s, name=sheet_name, rows=nr, headers=headers, type=kind, text_length=text_length, header_row=header_row, trailing_scalar_offset=scalar_offset, cache_count=nc, cache_indices=list(indices), cache_sha256=hashlib.sha256(raw[cache_start:p]).hexdigest()))
    old = parse_book(raw)
    assert p == len(raw) and old['name'] == name and (old['ver'] == version)
    return (output, details, p)

def apply_spans(raw, changes):
    """changes are ordered-independent (start,stop,expected,replacement)."""
    changes = sorted(changes)
    end = 0
    pieces = []
    inverse = []
    output_cursor = 0
    for start, stop, expected, replacement in changes:
        assert start >= end and stop >= start
        assert raw[start:stop] == expected
        gap = raw[end:start]
        pieces.extend((gap, replacement))
        output_cursor += len(gap)
        inverse.append((output_cursor, output_cursor + len(replacement), replacement, expected))
        output_cursor += len(replacement)
        end = stop
    pieces.append(raw[end:])
    result = b''.join(pieces)
    assert reverse_spans(result, inverse) == raw
    return (result, inverse)

def reverse_spans(raw, changes):
    end = 0
    pieces = []
    for start, stop, expected, replacement in sorted(changes):
        assert start >= end and raw[start:stop] == expected
        pieces.extend((raw[end:start], replacement))
        end = stop
    pieces.append(raw[end:])
    return b''.join(pieces)

def patch_cells(raw, edits):
    mapping, sheets, tail = slots(raw)
    changed = []
    lengths = {}
    for sheet in sheets:
        s = sheet['sheet']
        actual = sum((len(value.encode('utf-16-le')) // 2 for (si, _, _), (value, _, _) in mapping.items() if si == s))
        assert sheet['text_length'] == actual, (s, sheet['text_length'], actual)
        lengths[s] = actual
    for key, (source, target) in edits.items():
        actual, start, stop = mapping[key]
        assert actual == source, (key, actual, source)
        if source != target:
            changed.append((start, stop, raw[start:stop], encoded(target)))
            lengths[key[0]] += len(target.encode('utf-16-le')) // 2 - len(source.encode('utf-16-le')) // 2
    for sheet in sheets:
        s = sheet['sheet']
        if lengths[s] != sheet['text_length']:
            start = sheet['trailing_scalar_offset'] + 4
            expected = struct.pack('<I', sheet['text_length'])
            changed.append((start, start + 4, expected, struct.pack('<I', lengths[s])))
    output, inverse = apply_spans(raw, changed)
    result, after_sheets, after_tail = slots(output)
    assert sheets == [dict(d, trailing_scalar_offset=o['trailing_scalar_offset'], text_length=o['text_length']) for d, o in zip(after_sheets, sheets)]
    assert all((d['text_length'] == lengths[d['sheet']] for d in after_sheets))
    assert raw[tail:] == output[after_tail:]
    assert result.keys() == mapping.keys()
    for key, (source, _, _) in mapping.items():
        assert result[key][0] == (edits[key][1] if key in edits else source), key
    return (output, dict(cells_changed=sum((source != target for source, target in edits.values())), source_text_lengths={s['sheet']: s['text_length'] for s in sheets}, candidate_text_lengths=lengths, source_sha256=hashlib.sha256(raw).hexdigest(), output_sha256=hashlib.sha256(output).hexdigest(), tail_bytes=len(raw) - tail, tail_sha256=hashlib.sha256(raw[tail:]).hexdigest(), inverse_proven=True))
