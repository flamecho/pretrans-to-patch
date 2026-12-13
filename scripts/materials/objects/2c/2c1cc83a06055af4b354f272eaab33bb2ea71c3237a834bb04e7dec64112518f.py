"""Read footer-based native GBNL tables and append translated string values."""
import _ptp_source_config_80e860080d as _ptp_config
import struct

def read(blob):
    footer = len(blob) - 64
    h = struct.unpack_from('<16I', blob, footer)
    assert blob[footer:footer + 4] == b'GBNL' and h[1:4] == (1, 16, 4)
    assert h[5] == 0 and h[12:] == (8, 0, 0, 0)
    count, stride, fields, types, string_count, pool = h[6:12]
    assert count * stride <= types and types + fields * 4 <= (pool or footer)
    columns = list(struct.iter_unpack('<HH', blob[types:types + fields * 4]))
    strings = {}
    cursor = pool
    for _ in range(string_count):
        end = blob.index(0, cursor)
        strings[cursor - pool] = blob[cursor:end].decode('utf-8')
        cursor = end + 1
    assert all((b == 0 for b in blob[cursor:footer])) if string_count else True
    values = []
    for row in range(count):
        for kind, off in columns:
            if kind == 5:
                key, = struct.unpack_from('<Q', blob, row * stride + off)
                assert key in strings, (row, off, key)
                values.append({'row': row, 'column': off, 'offset': key, 'text': strings[key]})
    return {'footer': footer, 'header': h, 'columns': columns, 'strings': strings, 'pool_end': cursor, 'values': values}

def rewrite(blob, edits):
    source = read(blob)
    assert set(edits) <= {(v['row'], v['column']) for v in source['values']}
    output = bytearray(blob[:source['pool_end']])
    extra = {}
    for value in source['values']:
        text = edits.get((value['row'], value['column']), value['text'])
        if text == value['text']:
            continue
        if text not in extra:
            extra[text] = len(output) - source['header'][11]
            output.extend(text.encode('utf-8') + b'\x00')
        struct.pack_into('<Q', output, value['row'] * source['header'][7] + value['column'], extra[text])
    output.extend(b'\x00' * (-len(output) % 16))
    h = list(source['header'])
    h[10] += len(extra)
    output.extend(struct.pack('<16I', *h))
    check = read(output)
    for before, after in zip(source['values'], check['values']):
        assert (before['row'], before['column']) == (after['row'], after['column'])
        assert after['text'] == edits.get((before['row'], before['column']), before['text'])
    return bytes(output)
if __name__ == '__main__':
    from pathlib import Path
    import re
    root = Path(__file__).resolve().parents[1] / _ptp_config.value('input_38654327f7')
    for path in root.glob('*.gbin'):
        source = read(path.read_bytes())
        jp = [v for v in source['values'] if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', v['text'])]
        if jp:
            print(path.name, source['columns'], len(jp))
            for row in jp[:40]:
                print(row)
