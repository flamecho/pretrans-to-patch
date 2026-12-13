"""Rewrite display literals and neutralize redundant native line commands."""
from bisect import bisect_right
from collections import Counter, defaultdict
import struct
from bws_stcm_rewrite import layout, u

def literals(blob, commands=None):
    if commands is None:
        _, commands, _ = layout(blob)
    for start, (op, count, size) in commands.items():
        end = start + size
        for pos in range(start + 12 + count * 12 + 16, end - 3, 4):
            length = u(blob, pos - 4)
            if not (4 <= length <= end - pos and length % 4 == 0):
                continue
            if u(blob, pos - 8) != 1 or u(blob, pos - 12) * 4 != length:
                continue
            body = blob[pos:pos + length]
            zero = body.find(0)
            if zero < 0 or any(body[zero:]):
                continue
            try:
                text = body[:zero].decode('utf-8')
            except UnicodeError:
                continue
            if text and all((ord(c) >= 32 or c in '\n\t\r' for c in text)):
                yield {'pos': pos, 'length': length, 'start': start, 'op': op, 'text': text}

def rewrite(blob, values, noops, stats):
    _, commands, refs = layout(blob)
    starts = list(commands)
    edits = {}
    size_delta = Counter()
    assert noops <= set(commands)
    for pos, (source, target) in values.items():
        start = starts[bisect_right(starts, pos) - 1]
        op, count, size = commands[start]
        length = u(blob, pos - 4)
        assert u(blob, pos - 8) == 1 and u(blob, pos - 12) * 4 == length
        assert pos + length <= start + size
        assert blob[pos:pos + length].rstrip(b'\x00').decode('utf-8') == source
        assert '\x00' not in target
        payload = target.encode('utf-8') + b'\x00'
        payload = payload.ljust(len(payload) + 3 & ~3, b'\x00')
        edits[pos] = (start, length, payload)
        size_delta[start] += len(payload) - length
    chunks = []
    boundaries = []
    changes = []
    delta = last = 0
    for pos, (start, length, payload) in sorted(edits.items()):
        assert last <= pos
        chunks.extend((blob[last:pos], payload))
        last = pos + length
        delta += len(payload) - length
        boundaries.append(last)
        changes.append(delta)
    chunks.append(blob[last:])
    output = bytearray(b''.join(chunks))

    def position(old):
        idx = bisect_right(boundaries, old) - 1
        return old + (changes[idx] if idx >= 0 else 0)
    literal_starts = sorted(edits)
    for field in refs:
        value = u(blob, field)
        idx = bisect_right(literal_starts, value) - 1
        assert idx < 0 or value >= literal_starts[idx] + edits[literal_starts[idx]][1], hex(value)
        struct.pack_into('<I', output, position(field), position(value))
    for pos, (start, length, payload) in edits.items():
        struct.pack_into('<I', output, position(pos - 12), len(payload) // 4)
        struct.pack_into('<I', output, position(pos - 4), len(payload))
    for start, delta in size_delta.items():
        struct.pack_into('<I', output, position(start + 8), commands[start][2] + delta)
    for start in noops:
        assert commands[start][0] == 1210
        struct.pack_into('<I', output, position(start), 1202)
    _, after, after_refs = layout(output)
    assert list(after) == [position(p) for p in starts]
    assert after_refs == [position(p) for p in refs]
    for field in refs:
        assert u(output, position(field)) == position(u(blob, field))
    for start, row in commands.items():
        expected = (1202 if start in noops else row[0], row[1], row[2] + size_delta[start])
        assert after[position(start)] == expected
    undo = bytearray(output)
    for field in refs:
        struct.pack_into('<I', undo, position(field), u(blob, field))
    for start in noops:
        struct.pack_into('<I', undo, position(start), u(blob, start))
    for start in size_delta:
        struct.pack_into('<I', undo, position(start + 8), u(blob, start + 8))
    for pos in edits:
        for field in (pos - 12, pos - 4):
            struct.pack_into('<I', undo, position(field), u(blob, field))
    restored = []
    last = 0
    for pos, (start, length, payload) in sorted(edits.items()):
        at = position(pos)
        restored.extend((undo[last:at], blob[pos:pos + length]))
        last = at + len(payload)
    restored.append(undo[last:])
    assert b''.join(restored) == blob
    stats.update(scripts=1, commands=len(commands), relocated_references=len(refs), rewritten_literals=len(edits), redundant_line_commands=len(noops), byte_exact_undo_scripts=1)
    return (bytes(output), position)
