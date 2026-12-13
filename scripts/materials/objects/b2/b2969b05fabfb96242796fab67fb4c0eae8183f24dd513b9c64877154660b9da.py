"""PSV 32-bit GSTL/GBNL typed string tables; preserve all non-string fields."""
import struct

def read(data):
    footer = data[:4] != b'GSTL'
    at = len(data) - 64 if footer else 0
    h = struct.unpack_from('<16I', data, at)
    assert data[at:at + 4] == (b'GBNL' if footer else b'GSTL')
    assert h[1:4] == (1, 16, 4) and h[12] == 4 and (not any(h[13:]))
    base = 0 if footer else h[5]
    assert h[5] == (0 if footer else 64)
    count, stride, nfields, types, nstrings, pool = h[6:12]
    assert base + count * stride <= types and types + nfields * 4 <= (pool or at)
    columns = list(struct.iter_unpack('<HH', data[types:types + nfields * 4]))
    strings = {}
    p = pool
    for _ in range(nstrings):
        end = data.index(0, p)
        strings[p - pool] = data[p:end].decode('utf-8')
        p = end + 1
    assert not any(data[p:at if footer else len(data)]) if nstrings else True
    values = []
    for row in range(count):
        for kind, offset in columns:
            if kind == 5:
                ref = struct.unpack_from('<I', data, base + row * stride + offset)[0]
                if ref == 4294967295:
                    continue
                assert ref in strings, (row, offset, ref)
                values.append(dict(row=row, column=offset, offset=ref, text=strings[ref]))
    return dict(header=h, footer=footer, header_at=at, base=base, columns=columns, strings=strings, values=values, pool_end=p)

def rewrite(data, edits):
    table = read(data)
    h = list(table['header'])
    pool = h[11]
    assert set(edits) <= {(v['row'], v['column']) for v in table['values']}
    out = bytearray(data[:table['pool_end']])
    extra = {}
    for value in table['values']:
        key = (value['row'], value['column'])
        text = edits.get(key, value['text'])
        if text == value['text']:
            continue
        assert '\x00' not in text
        if text not in extra:
            extra[text] = len(out) - pool
            out.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<I', out, table['base'] + value['row'] * h[7] + value['column'], extra[text])
    h[10] += len(extra)
    if table['footer']:
        out.extend(b'\x00' * (-len(out) % 16))
        out.extend(struct.pack('<16I', *h))
    else:
        out.extend(data[table['pool_end']:])
        struct.pack_into('<16I', out, 0, *h)
    result = bytes(out)
    after = read(result)
    assert len(after['values']) == len(table['values'])
    for a, b in zip(table['values'], after['values']):
        assert (a['row'], a['column']) == (b['row'], b['column'])
        assert b['text'] == edits.get((a['row'], a['column']), a['text'])
    return result
