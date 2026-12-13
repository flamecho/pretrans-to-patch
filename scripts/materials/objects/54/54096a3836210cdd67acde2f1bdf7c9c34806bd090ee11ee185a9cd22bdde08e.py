"""Read the actual fixed-record BWS glossary resources in SCRIPT[/_fd]/10.DAT."""
import _ptp_source_config_e4007157ff as _ptp_config
import struct
STRIDE = 914
FIELDS = {'term': (54, 80), 'reading': (134, 80), 'definition': (214, 700)}

def read(blob):
    count, version = struct.unpack_from('<II', blob)
    assert version == 8 and len(blob) == 8 + count * STRIDE
    rows = []
    for index in range(count):
        base = 8 + index * STRIDE
        raw = blob[base:base + STRIDE]
        group, ident = struct.unpack_from('<HH', raw)
        key = raw[4:44].split(b'\x00', 1)[0].decode('utf-8')
        row = {'index': index, 'group': group, 'id': ident, 'key': key, 'offset': base}
        for field, (offset, size) in FIELDS.items():
            slot = raw[offset:offset + size]
            end = slot.index(0)
            assert all((b in (0, 255) for b in slot[end + 1:])), (index, field)
            row[field] = slot[:end].decode('utf-8')
        rows.append(row)
    assert len({r['key'] for r in rows}) == count
    return rows

def rewrite(blob, values, groups=None):
    rows = read(blob)
    output = bytearray(blob)
    edits = []
    for row in rows:
        if groups is not None and row['index'] in groups:
            group = groups[row['index']]
            assert 1 <= group <= 11
            if group != row['group']:
                struct.pack_into('<H', output, row['offset'], group)
                edits.append((row['offset'], 2))
        for field, (offset, size) in FIELDS.items():
            key = (row['index'], field)
            if key not in values:
                continue
            text = values[key]
            assert '\x00' not in text
            payload = text.encode('utf-8') + b'\x00'
            limit = min(size, 698) if field == 'definition' else size
            assert len(payload) <= limit, (row['index'], row['term'], field, len(payload), limit)
            if text == row[field]:
                continue
            start = row['offset'] + offset
            output[start:start + size] = payload.ljust(size, b'\xff')
            edits.append((start, size))
    after = read(output)
    for before, actual in zip(rows, after):
        for key in ('index', 'id', 'key', 'offset'):
            assert before[key] == actual[key]
        assert actual['group'] == (groups or {}).get(before['index'], before['group'])
        for field in FIELDS:
            assert actual[field] == values.get((before['index'], field), before[field])
    undo = bytearray(output)
    for start, size in edits:
        undo[start:start + size] = blob[start:start + size]
    assert undo == blob and len(output) == len(blob)
    return (bytes(output), len(edits))
if __name__ == '__main__':
    from pathlib import Path
    import json
    root = Path(__file__).resolve().parents[1] / _ptp_config.value('input_812cd1edb0')
    for name in ('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'):
        rows = read((root / name).read_bytes())
        print(name, len(rows))
        for row in rows:
            print(json.dumps(row, ensure_ascii=False))
