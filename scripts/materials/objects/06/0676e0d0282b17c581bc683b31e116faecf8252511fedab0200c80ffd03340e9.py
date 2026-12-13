"""Title-specific Sanctuary MES instruction reader; all script payload bytes accounted."""
import struct

def parse(data):
    count, = struct.unpack_from('<I', data)
    head = 4 + count * 4
    assert head + 2 <= len(data) and data[head:head + 2] == b'j\x01'
    offsets = list(struct.unpack_from('<' + 'I' * count, data, 4)) if count else []
    code = data[head:]
    p = 2
    records = []
    while p < len(code):
        op = code[p]
        if op == 0:
            assert not any(code[p:]), (p, code[p:p + 24])
            break
        if op < 41:
            n = 3
            field = None
            arg = None
        elif op < 47:
            field = p + 2
            arg = code[p + 1]
            end = code.index(0, field)
            n = end + 1 - p
        elif op < 79:
            field = p + 1
            arg = None
            end = code.index(0, field)
            n = end + 1 - p
        else:
            n = 9
            field = None
            arg = None
        assert p + n <= len(code), (hex(p), hex(op), n, len(code))
        records.append(dict(position=p, offset=head + p, op=op, size=n, field=None if field is None else head + field, arg=arg, raw=None if field is None else code[field:p + n - 1]))
        p += n
    starts = {r['position'] for r in records}
    assert all((p in starts for p in offsets)), [(x, code[x:x + 8]) for x in offsets if x not in starts][:5]
    return dict(header_size=head, offsets=offsets, records=records, code_end=p, tail=code[p:])

def decode(raw):
    return bytes((x + 32 & 255 for x in raw)).decode('cp932')

def encode(raw):
    result = bytes((x - 32 & 255 for x in raw))
    assert b'\x00' not in result
    return result
