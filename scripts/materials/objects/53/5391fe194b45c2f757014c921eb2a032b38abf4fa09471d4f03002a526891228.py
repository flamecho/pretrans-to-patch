"""Typed little-endian GSTL table reader and append-only value rewriter."""
from pathlib import Path
import struct

def read(raw):
    h = struct.unpack_from('<16I', raw)
    assert raw[:4] == b'GSTL' and h[1:5] == (1, 16, 4, 1) and (h[5] == 64) and (h[12] == 8) and (not any(h[13:]))
    base, count, stride, nfields, types, nstrings, pool = h[5:12]
    assert base + count * stride == types and types + nfields * 4 == pool
    columns = list(struct.iter_unpack('<HH', raw[types:pool]))
    assert columns == [(5, 0), (0, 8), (5, 16)] and stride == 24
    strings = {}
    cursor = pool
    for i in range(nstrings):
        end = raw.index(0, cursor)
        strings[cursor - pool] = raw[cursor:end].decode('utf-8')
        cursor = end + 1
    assert all((b == 0 for b in raw[cursor:]))
    rows = []
    for i in range(count):
        key, ident, value = struct.unpack_from('<3Q', raw, base + i * stride)
        assert key in strings and value in strings, (i, key, value)
        rows.append({'index': i, 'id': ident, 'key': strings[key], 'value': strings[value], 'key_offset': key, 'value_offset': value})
    assert len(set((r['key'] for r in rows))) == count
    return {'header': h, 'rows': rows, 'strings': strings, 'pool_end': cursor}

def rewrite(raw, values):
    source = read(raw)
    h = source['header']
    header = bytearray(raw[:64])
    base, count, stride, nfields, types, nstrings, pool = h[5:12]
    assert set(values) <= {r['key'] for r in source['rows']}
    result = bytearray(raw[:source['pool_end']])
    appended = {}
    changed = []
    for row in source['rows']:
        if row['key'] not in values or values[row['key']] == row['value']:
            continue
        text = values[row['key']]
        assert '\x00' not in text
        if text not in appended:
            appended[text] = len(result) - pool
            result.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<Q', result, base + row['index'] * stride + 16, appended[text])
        changed.append(row['key'])
    struct.pack_into('<I', result, 40, nstrings + len(appended))
    result.extend(raw[source['pool_end']:])
    check = read(result)
    assert len(check['rows']) == len(source['rows'])
    for a, b in zip(source['rows'], check['rows']):
        assert (a['index'], a['id'], a['key'], a['key_offset']) == (b['index'], b['id'], b['key'], b['key_offset'])
        assert b['value'] == values.get(a['key'], a['value'])
        if a['key'] not in changed:
            assert a == b
    return (bytes(result), changed)
if __name__ == '__main__':
    import argparse
    import json
    p = argparse.ArgumentParser()
    p.add_argument('source', type=Path)
    a = p.parse_args()
    data = read(a.source.read_bytes())
    print(json.dumps(data['rows'], ensure_ascii=False, indent=2))
