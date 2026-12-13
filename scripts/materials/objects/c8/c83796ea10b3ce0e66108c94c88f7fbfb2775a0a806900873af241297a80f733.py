"""This title's four-u32 STCM2L format; typed relocation and exact inverse proof."""
import struct
from bisect import bisect_right, bisect_left
from collections import Counter

def u(d, p):
    return struct.unpack_from('<I', d, p)[0]

def put(d, p, v):
    struct.pack_into('<I', d, p, v)

def layout(d):
    assert d[:6] == b'STCM2L'
    exp, n, gen, link = struct.unpack_from('<4I', d, 32)
    assert gen == 2 and (not any(d[48:80]))
    assert d[exp - 12:exp] == b'EXPORT_DATA\x00'
    assert link == exp + n * 40 + 16 and d[link - 16:link] == b'COLLECTION_LINK\x00'
    assert len(d) == link + 64 and u(d, link + 4) == len(d)
    assert not any(d[link:link + 4]) and (not any(d[link + 8:]))
    start = d.index(b'CODE_START_') + 12
    p = start
    cmd = {}
    refs = [32, 44, link + 4]
    calls = []
    branches = []
    while p < exp - 12:
        ic, op, np, size = struct.unpack_from('<4I', d, p)
        assert ic in (0, 1) and 16 + np * 12 <= size and (size % 4 == 0) and (p + size <= exp - 12), (hex(p), ic, hex(op), np, size)
        cmd[p] = (ic, op, np, size)
        if ic:
            refs.append(p + 4)
            calls.append(op)
        for at in range(p + 16, p + 16 + np * 12, 12):
            a, b, c = struct.unpack_from('<3I', d, at)
            if 0 < a < 1073741824:
                assert a % 4 == 0 and 96 <= a < exp - 12, (hex(p), hex(at), hex(a))
                refs.append(at)
            if a == 4294967105:
                assert b % 4 == 0 and start <= b < exp - 12 and (c == 1073741824)
                refs.append(at + 4)
                branches.append(b)
            else:
                assert b >= 1073741824 or b == 0, (hex(p), hex(a), hex(b), hex(c))
            assert c >= 1073741824 or c == 0, (hex(p), hex(a), hex(b), hex(c))
        p += size
    assert p == exp - 12
    assert set(calls + branches) <= set(cmd)
    for at in range(exp, exp + n * 40, 40):
        assert u(d, at) == 0 and u(d, at + 36) in cmd and d[at + 4:at + 36].split(b'\x00')[0]
        refs.append(at + 36)
    return (cmd, refs)

def rewrite(original, targets):
    commands, refs = layout(original)
    starts = list(commands)
    slots = {}
    edits = {}
    deltas = Counter()
    for field, text in targets.items():
        owner = starts[bisect_right(starts, field) - 1]
        ic, op, n, size = commands[owner]
        kind, words, one, length = struct.unpack_from('<4I', original, field)
        assert (kind, one) == (0, 1) and length == words * 4
        assert owner + 16 + n * 12 <= field and field + 16 + length <= owner + size
        raw = original[field + 16:field + 16 + length]
        zero = raw.index(0)
        assert not any(raw[zero:])
        raw[:zero].decode('utf-8')
        assert '\x00' not in text
        payload = text.encode('utf-8') + b'\x00'
        payload = payload.ljust(len(payload) + 3 & ~3, b'\x00')
        slots[field] = (owner, length, len(payload))
        edits[field + 16] = (length, payload)
        deltas[owner] += len(payload) - length
    chunks = []
    ends = []
    totals = []
    last = delta = 0
    for at, (length, payload) in sorted(edits.items()):
        assert last <= at
        chunks.extend((original[last:at], payload))
        last = at + length
        delta += len(payload) - length
        ends.append(last)
        totals.append(delta)
    chunks.append(original[last:])
    out = bytearray(b''.join(chunks))
    positions = sorted(edits)

    def shift(p):
        i = bisect_right(ends, p) - 1
        return p + (totals[i] if i >= 0 else 0)
    writes = {}
    for p in refs:
        v = u(original, p)
        i = bisect_left(positions, v) - 1
        assert i < 0 or v >= ends[i]
        assert v not in edits
        writes[p] = shift(v)
    for p, d in deltas.items():
        writes[p + 12] = commands[p][3] + d
    for field, (_, old, new) in slots.items():
        writes[field + 4] = new // 4
        writes[field + 12] = new
    for p, v in writes.items():
        put(out, shift(p), v)
    after, r2 = layout(out)
    assert list(after) == [shift(p) for p in commands] and r2 == [shift(p) for p in refs]
    for p in refs:
        assert u(out, shift(p)) == shift(u(original, p))
    reverse = bytearray(out)
    for p in writes:
        put(reverse, shift(p), u(original, p))
    chunks = []
    last = 0
    for at, (length, payload) in sorted(edits.items()):
        q = shift(at)
        assert out[q:q + len(payload)] == payload
        chunks.extend((reverse[last:q], original[at:at + length]))
        last = q + len(payload)
    chunks.append(reverse[last:])
    assert b''.join(chunks) == original
    skips = {p: (4, 4) for p in writes}
    for field, (_, old, new) in slots.items():
        skips[field + 16] = (old, new)
    oldlast = newlast = 0
    for at, (a, b) in sorted(skips.items()):
        q = shift(at)
        assert original[oldlast:at] == out[newlast:q]
        oldlast = at + a
        newlast = q + b
    assert original[oldlast:] == out[newlast:]
    for field, text in targets.items():
        q = shift(field)
        n = u(out, q + 12)
        assert out[q + 16:q + 16 + n].rstrip(b'\x00').decode('utf-8') == text
    return (bytes(out), dict(commands=len(commands), references=len(refs), changed_slots=len(targets), inverse_identical=True, untouched_intervals_identical=True), {field: shift(field) for field in targets})
