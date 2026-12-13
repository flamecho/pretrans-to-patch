"""Guarded GHP 1.0.0 STCM layout, including its init global array references."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
import stcm_typed_rewrite as typed

def u(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def layout(data, generation=2):
    assert data.startswith(b'STCM2L')
    export, count, gen, link, *zeros = struct.unpack_from('<12I', data, 32)
    assert gen == generation and (not any(zeros))
    assert data[export - 12:export] == b'EXPORT_DATA\x00'
    assert link == export + count * 40 + 16 and data[link - 16:link] == b'COLLECTION_LINK\x00'
    assert len(data) == link + 64 and u(data, link + 4) == len(data)
    assert not any(data[link:link + 4]) and (not any(data[link + 8:]))
    start = data.index(b'CODE_START_') + 16
    pos = start
    commands = {}
    refs = [32, 44, link + 4]
    calls = []
    anchors = set()
    while pos < export - 8:
        op, n, size = struct.unpack_from('<3I', data, pos)
        assert 12 + n * 12 <= size and size % 4 == 0 and (pos + size <= export - 8)
        commands[pos] = (op, n, size)
        anchors.add(pos)
        if (op, n, size) == (0, 0, 16):
            anchors.add(pos + 12)
        if 4096 <= op < 1073741824:
            refs.append(pos)
            calls.append(op)
        for field in range(pos + 12, pos + 12 + n * 12, 12):
            a, b, c = struct.unpack_from('<3I', data, field)
            if 0 < a < 1073741824:
                assert a % 4 == 0 and 80 <= a < export - 8
                refs.append(field)
            if a == 4294967105:
                assert b % 4 == 0 and start <= b < export - 8 and (c == 1073741824)
                refs.append(field + 4)
            elif op == 4294967060 and 80 <= b < a < start and (a % 4 == b % 4 == 0) and (c == 1073741824) and (u(data, b) == u(data, a) == 0) and (u(data, b + 8) == u(data, a + 8) == 1):
                refs.append(field + 4)
            else:
                assert b >= 1073741824 or b == 0, (pos, field, a, b, c)
            assert c >= 1073741824 or c == 0
        pos += size
    assert pos == export - 8 and data[pos:export] == b'RT_DATA\x00'
    assert set(calls) <= anchors
    for field in range(export, export + count * 40, 40):
        assert u(data, field) == 0 and u(data, field + 36) in anchors
        assert data[field + 4:field + 36].split(b'\x00', 1)[0]
        refs.append(field + 36)
    return (commands, refs)
typed.layout = layout
rewrite = typed.rewrite
verify = typed.verify
