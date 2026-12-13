"""Isolated unsigned CPK metadata helpers; source bytes checked per title."""
import struct
from cpk import CPK, UTF, TYPE_SIZE, utf_decrypt

def patch_utf(encoded, updates):
    encrypted = not encoded.startswith(b'@UTF')
    raw = bytearray(utf_decrypt(encoded) if encrypted else encoded)
    table = UTF(raw)
    cols = {}
    row = 0
    col = 32
    for column in table.columns:
        storage, typ, name = (column['storage'], column['type'], column['name'])
        size = TYPE_SIZE[typ]
        col += 5
        if storage == 48:
            cols[name] = (typ, col, None)
            col += size
        elif storage == 80:
            cols[name] = (typ, table.rows_off + row, table.row_len)
            row += size
    assert row == table.row_len
    for index, fields in updates.items():
        for name, value in fields.items():
            typ, start, stride = cols[name]
            if stride is None:
                assert len(updates) == 1 or all((r.get(name) == value for r in updates.values()))
            raw[start + (stride or 0) * index:start + (stride or 0) * index + TYPE_SIZE[typ]] = value.to_bytes(TYPE_SIZE[typ], 'big')
    result = bytes(raw)
    check = UTF(result)
    for index, fields in updates.items():
        assert all((check.rows[index][k] == v for k, v in fields.items()))
    return utf_decrypt(result) if encrypted else result

def check_simple_gtoc(archive):
    h = archive.hdr
    start = h['GtocOffset']
    size = h['GtocSize']
    count = len(archive.entries)
    assert start and size and (start + size <= h['ContentOffset'])
    segment = archive._read(start, size)
    assert segment[:4] == b'GTOC' and struct.unpack_from('<Q', segment, 8)[0] + 16 == size
    table = UTF(segment)
    info, = table.rows
    assert table.table_name == 'CpkGtocInfo'
    assert (info['Glink'], info['Flink'], info['Attr']) == (2, count + 1, 1)
    groups = UTF(info['Gdata'])
    files = UTF(info['Fdata'])
    attrs = UTF(info['AttrData'])
    assert groups.table_name == 'CpkGtocGlink' and groups.rows == [{'Gname': '', 'Next': 0, 'Child': -1}, {'Gname': '(none)', 'Next': 0, 'Child': 0}]
    assert files.table_name == 'CpkGtocFlink' and len(files.rows) == count + 1
    assert sorted((row['SortFlink'] for row in files.rows)) == [*range(1, count + 1), count]
    assert all((row['Aindex'] == 0 and -1 <= row['Next'] <= count and (-1 <= row['Child'] <= count) for row in files.rows))
    assert attrs.table_name == 'CpkGtocAttr' and len(attrs.rows) == 1
    expected = {'Aname': '', 'Align': h['Align'], 'Files': 0, 'FileSize': 0}
    row = attrs.rows[0]
    assert all((row.get(k) == v for k, v in expected.items()))
    assert set(row) - set(expected) <= {'AlignHighBit'} and row.get('AlignHighBit', 0) == 0
    return segment
