"""Historical typed layout, gated against the exact Senjou source before use."""
import struct

def u(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def put(data, offset, value):
    struct.pack_into('<I', data, offset, value)

def layout(data, generation=2):
    assert data.startswith(b'STCM2L')
    export, count, gen, link, z1, z2, z3, z4, z5, z6, z7, z8 = struct.unpack_from('<12I', data, 32)
    assert gen == generation and (not any((z1, z2, z3, z4, z5, z6, z7, z8)))
    assert data[export - 12:export] == b'EXPORT_DATA\x00'
    assert link == export + count * 40 + 16 and data[link - 16:link] == b'COLLECTION_LINK\x00'
    assert len(data) == link + 64 and u(data, link + 4) == len(data)
    assert not any(data[link:link + 4]) and (not any(data[link + 8:]))
    start = data.index(b'CODE_START_') + 16
    pos = start
    commands = {}
    refs = [32, 44, link + 4]
    call_refs = []
    anchors = set()
    while pos < export - 8:
        op, n, size = struct.unpack_from('<3I', data, pos)
        assert 12 + n * 12 <= size and size % 4 == 0 and (pos + size <= export - 8), (hex(pos), hex(op), n, size)
        commands[pos] = (op, n, size)
        anchors.add(pos)
        if (op, n, size) == (0, 0, 16):
            anchors.add(pos + 12)
        if 4096 <= op < 1073741824:
            refs.append(pos)
            call_refs.append(op)
        for field in range(pos + 12, pos + 12 + 12 * n, 12):
            a, b, c = struct.unpack_from('<3I', data, field)
            if 0 < a < 1073741824:
                assert a % 4 == 0 and 80 <= a < export - 8
                refs.append(field)
            if a == 4294967105:
                assert b % 4 == 0 and start <= b < export - 8 and (c == 1073741824)
                refs.append(field + 4)
            elif op == 4294967060 and (a, b, c) == (772, 672, 1073741824):
                assert b < a < start and data[b:b + 12] == struct.pack('<3I', 0, 1, 1)
                assert data[a:a + 12] == struct.pack('<3I', 0, 7, 1)
                refs.append(field + 4)
            else:
                assert b >= 1073741824 or b == 0, (pos, field, a, b, c)
            assert c >= 1073741824 or c == 0, (pos, field, a, b, c)
        pos += size
    assert pos == export - 8 and data[pos:export] == b'RT_DATA\x00'
    assert set(call_refs) <= anchors
    for field in range(export, export + count * 40, 40):
        assert u(data, field) == 0 and u(data, field + 36) in anchors
        _name = data[field + 4:field + 36].split(b'\x00', 1)[0]
        assert _name
        refs.append(field + 36)
    return (commands, refs)
