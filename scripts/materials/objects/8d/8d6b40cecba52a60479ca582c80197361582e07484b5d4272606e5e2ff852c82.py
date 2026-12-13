"""Rewrite explicit STCM string objects and prove exact inverse preservation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_left, bisect_right
from collections import Counter
import struct
from ghp_stcm_rewrite import layout

def u(data, p):
    return struct.unpack_from('<I', data, p)[0]

def put(data, p, value):
    struct.pack_into('<I', data, p, value)

def rewrite(original, targets, encoding='utf-8'):
    generation = u(original, 40)
    commands, refs = layout(original, generation)
    starts = list(commands)
    edits = {}
    deltas = Counter()
    slots = {}
    for field, text in targets.items():
        owner = starts[bisect_right(starts, field) - 1]
        op, n, size = commands[owner]
        kind, words, one, length = struct.unpack_from('<4I', original, field)
        assert (kind, one) == (0, 1) and length == words * 4
        assert owner + 12 + 12 * n <= field and field + 16 + length <= owner + size
        old = original[field + 16:field + 16 + length]
        zero = old.index(0)
        assert not any(old[zero:])
        old[:zero].decode(encoding)
        data = text.encode(encoding) + b'\x00'
        data = data.ljust(len(data) + 3 & ~3, b'\x00')
        assert field not in slots and '\x00' not in text
        slots[field] = (owner, length, len(data))
        edits[field + 16] = (length, data)
        deltas[owner] += len(data) - length
    chunks = []
    ends = []
    cumulative = []
    last = delta = 0
    for at, (length, payload) in sorted(edits.items()):
        assert last <= at
        chunks.extend((original[last:at], payload))
        last = at + length
        delta += len(payload) - length
        ends.append(last)
        cumulative.append(delta)
    chunks.append(original[last:])
    output = bytearray(b''.join(chunks))
    positions = sorted(edits)

    def shift(p):
        i = bisect_right(ends, p) - 1
        return p + (cumulative[i] if i >= 0 else 0)
    writes = {}
    for p in refs:
        value = u(original, p)
        i = bisect_left(positions, value) - 1
        assert i < 0 or value >= ends[i]
        assert value not in edits
        writes[p] = shift(value)
    for p, d in deltas.items():
        writes[p + 8] = commands[p][2] + d
    for field, (_, oldlen, newlen) in slots.items():
        writes[field + 4] = newlen // 4
        writes[field + 12] = newlen
    for p, v in writes.items():
        put(output, shift(p), v)
    newcmds, newrefs = layout(output, generation)
    assert list(newcmds) == [shift(p) for p in commands] and newrefs == [shift(p) for p in refs]
    for p in refs:
        assert u(output, shift(p)) == shift(u(original, p))
    for p in writes:
        put(output, shift(p), u(original, p))
    backwards = []
    last = 0
    for at, (oldlen, payload) in sorted(edits.items()):
        p = shift(at)
        assert output[p:p + len(payload)] == payload
        backwards.extend((output[last:p], original[at:at + oldlen]))
        last = p + len(payload)
    backwards.append(output[last:])
    assert b''.join(backwards) == original
    for p, v in writes.items():
        put(output, shift(p), v)
    return (bytes(output), {'commands': len(commands), 'references': len(refs), 'slots': len(slots), 'generation': generation})

def verify(original, patched, targets, encoding='utf-8'):
    generation = u(original, 40)
    before, r1 = layout(original, generation)
    after, r2 = layout(patched, generation)
    assert len(before) == len(after) and len(r1) == len(r2)
    mapping = dict(zip(before, after))
    starts = list(before)
    owned = {}
    actual = {}
    skips = {p: (4, 4) for p in r1}
    for field, text in targets.items():
        owner = starts[bisect_right(starts, field) - 1]
        owned.setdefault(owner, []).append(field)
    moves = []
    for owner, fields in owned.items():
        oldpos = owner
        newpos = mapping[owner]
        delta = 0
        for field in sorted(fields):
            newfield = newpos + field - oldpos
            oldlen = u(original, field + 12)
            newlen = u(patched, newfield + 12)
            assert u(patched, newfield) == 0 and u(patched, newfield + 4) * 4 == newlen and (u(patched, newfield + 8) == 1)
            data = patched[newfield + 16:newfield + 16 + newlen]
            zero = data.index(0)
            assert not any(data[zero:]) and newlen == zero + 4 & ~3
            value = data[:zero].decode(encoding)
            assert value == targets[field]
            actual[field] = value
            skips[field + 4] = (4, 4)
            skips[field + 12] = (4, 4)
            skips[field + 16] = (oldlen, newlen)
            moves.append((field + 16 + oldlen, newlen - oldlen))
            delta += newlen - oldlen
            oldpos = field + 16 + oldlen
            newpos = newfield + 16 + newlen
        assert after[mapping[owner]][2] == before[owner][2] + delta
        skips[owner + 8] = (4, 4)
    ends = []
    totals = []
    d = 0
    for end, diff in sorted(moves):
        d += diff
        ends.append(end)
        totals.append(d)

    def shift(p):
        i = bisect_right(ends, p) - 1
        return p + (totals[i] if i >= 0 else 0)
    assert [shift(p) for p in before] == list(after) and [shift(p) for p in r1] == r2
    for p, q in zip(r1, r2):
        assert u(patched, q) == shift(u(original, p))
    lastold = lastnew = 0
    for p, (ol, nl) in sorted(skips.items()):
        q = shift(p)
        assert original[lastold:p] == patched[lastnew:q]
        lastold = p + ol
        lastnew = q + nl
    assert original[lastold:] == patched[lastnew:]
    return (actual, {'commands': len(after), 'references': len(r2), 'slots': len(actual)})

def rewrite_soft(original, targets, additions, encoding='utf-8'):
    """Append only proven same-frame BODY records, then relocate native references."""
    middle, proof = rewrite(original, {p: t for p, t in targets.items() if p >= 0}, encoding)
    if not additions:
        return (middle, dict(proof, inserted_soft_lines=0, added_fields={}))
    gen = u(original, 40)
    before, _ = layout(original, gen)
    commands, refs = layout(middle, gen)
    owners = dict(zip(before, commands))
    insertions = {}
    expected = {}
    shapes = {}
    flag_writes = {}
    for row in additions:
        owner = owners[row['owner']]
        op, n, size = commands[owner]
        prefix = u(middle, owner + 12) - owner
        callflag = u(middle, owner - 4)
        oldflag = u(middle, owner + size - 4)
        assert n == 1 and oldflag in (0, 1)
        if op == 1210:
            assert prefix == 24 and callflag == 0
        elif prefix == 24:
            assert callflag == 1 and row.get('body_call') == before[row['owner']][0]
        else:
            assert prefix == 40 and callflag == 1 and (row.get('body_call') == before[row['owner']][0])
        header = owner + prefix
        assert header + 16 + u(middle, header + 12) == owner + size - 4
        assert all((u(middle, p) != owner + size - 4 for p in refs))
        flag_writes[owner + size - 4] = (oldflag, callflag)
        shapes[owner + size] = (prefix, oldflag, callflag)
        data = targets[row['field']].encode(encoding) + b'\x00'
        data = data.ljust(len(data) + 3 & ~3, b'\x00')
        command = bytearray(middle[owner:owner + prefix]) + bytearray(struct.pack('<4I', 0, len(data) // 4, 1, len(data))) + data + middle[owner + size - 4:owner + size]
        put(command, 8, len(command))
        put(command, 12, 0)
        insertions.setdefault(owner + size, []).append((row['field'], command))
        expected[row['field']] = targets[row['field']]
    atlist = sorted(insertions)
    sizes = [sum((len(cmd) for _, cmd in insertions[p])) for p in atlist]
    sums = []
    d = 0
    for n in sizes:
        d += n
        sums.append(d)

    def shift(p):
        i = bisect_right(atlist, p) - 1
        return p + (sums[i] if i >= 0 else 0)
    out = []
    last = 0
    added_fields = {}
    extra_starts = []
    extra_refs = []
    for anchor, size in zip(atlist, sizes):
        out.append(middle[last:anchor])
        pos = shift(anchor) - size
        prefix, oldflag, callflag = shapes[anchor]
        for j, (field, command) in enumerate(insertions[anchor]):
            if 4096 <= u(command, 0) < 1073741824:
                put(command, 0, shift(u(command, 0)))
                extra_refs.append(pos)
            put(command, 12, pos + prefix)
            put(command, len(command) - 4, callflag if j + 1 < len(insertions[anchor]) else oldflag)
            out.append(command)
            added_fields[field] = pos + prefix
            extra_starts.append(pos)
            extra_refs.append(pos + 12)
            pos += len(command)
        last = anchor
    out.append(middle[last:])
    out = bytearray(b''.join(out))
    for p in refs:
        put(out, shift(p), shift(u(middle, p)))
    for p, (oldflag, newflag) in flag_writes.items():
        put(out, shift(p), newflag)
    cmds2, refs2 = layout(out, gen)
    extra_set = set(extra_refs)
    assert list(cmds2) == sorted([shift(p) for p in commands] + extra_starts)
    assert [p for p in refs2 if p not in extra_set] == [shift(p) for p in refs]
    for p in refs:
        assert u(out, shift(p)) == shift(u(middle, p))
    reverse = bytearray(out)
    for p in refs:
        put(reverse, shift(p), u(middle, p))
    for p, (oldflag, newflag) in flag_writes.items():
        put(reverse, shift(p), oldflag)
    restored = []
    last = 0
    for anchor, size in zip(atlist, sizes):
        p = shift(anchor) - size
        restored.append(reverse[last:p])
        last = p + size
    restored.append(reverse[last:])
    assert b''.join(restored) == middle
    proof.update(inserted_soft_lines=len(additions), added_fields=added_fields, commands=len(cmds2), references=len(refs2), slots=len(targets))
    return (bytes(out), proof)

def verify_soft(original, patched, targets, additions, encoding='utf-8'):
    if not additions:
        return verify(original, patched, targets, encoding)
    gen = u(original, 40)
    before, _ = layout(original, gen)
    after, refs = layout(patched, gen)
    extra_by_owner = {}
    for row in additions:
        extra_by_owner.setdefault(row['owner'], []).append(row)
    iterator = iter(after)
    ranges = []
    extra_refs = set()
    extra_values = {}
    flag_restores = {}
    for p in before:
        q = next(iterator)
        original_q = q
        rows = extra_by_owner.get(p, [])
        for j, row in enumerate(rows):
            extra = next(iterator)
            op, n, size = after[extra]
            prefix = u(original, p + 12) - p
            newflag = u(original, p - 4)
            oldflag = u(original, p + before[p][2] - 4)
            assert n == 1 and extra == q + after[q][2] and (prefix in (24, 40)) and (oldflag in (0, 1))
            if before[p][0] == 1210:
                assert op == 1210 and prefix == 24 and (newflag == 0)
            else:
                assert row.get('body_call') == before[p][0] and op == after[original_q][0] and (prefix in (24, 40)) and (newflag == 1)
                extra_refs.add(extra)
            assert u(patched, q + after[q][2] - 4) == newflag
            assert u(patched, extra + 12) == extra + prefix and patched[extra + 16:extra + prefix] == original[p + 16:p + prefix]
            assert u(patched, extra + size - 4) == (newflag if j + 1 < len(rows) else oldflag)
            flag_restores[original_q + after[original_q][2] - 4] = oldflag
            f = extra + prefix
            length = u(patched, f + 12)
            assert u(patched, f) == 0 and u(patched, f + 4) * 4 == length and (u(patched, f + 8) == 1) and (f + 16 + length + 4 == extra + size)
            data = patched[f + 16:f + 16 + length]
            zero = data.index(0)
            assert not any(data[zero:])
            text = data[:zero].decode(encoding)
            assert text == targets[row['field']]
            extra_values[row['field']] = text
            ranges.append((extra, extra + size))
            extra_refs.add(extra + 12)
            q = extra
    assert next(iterator, None) is None and len(ranges) == len(additions)
    ends = [b for a, b in ranges]
    totals = []
    d = 0
    for a, b in ranges:
        d += b - a
        totals.append(d)

    def inverse(p):
        i = bisect_right(ends, p) - 1
        j = bisect_right([a for a, b in ranges], p) - 1
        assert j < 0 or p >= ranges[j][1], p
        return p - (totals[i] if i >= 0 else 0)
    stripped = bytearray(patched)
    for p in refs:
        if p not in extra_refs:
            put(stripped, p, inverse(u(patched, p)))
    for p, oldflag in flag_restores.items():
        put(stripped, p, oldflag)
    chunks = []
    last = 0
    for a, b in ranges:
        chunks.append(stripped[last:a])
        last = b
    chunks.append(stripped[last:])
    middle = b''.join(chunks)
    actual, proof = verify(original, middle, {p: t for p, t in targets.items() if p >= 0}, encoding)
    actual.update(extra_values)
    proof.update(commands=len(after), references=len(refs), inserted_soft_lines=len(additions), slots=len(actual))
    return (actual, proof)
