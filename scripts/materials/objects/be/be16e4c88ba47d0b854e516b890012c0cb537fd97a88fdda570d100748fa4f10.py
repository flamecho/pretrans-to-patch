"""Title-local CSR1.00 reader, source B957B0F4. No byte-pattern scanning."""
from pathlib import Path
import collections
import json
import struct
WORK = Path(__file__).resolve().parent
WIDTHS = {(6, 0): 1, (6, 2): 4, (6, 4): 1, (2, 0): 2, (3, 4): 2, (3, 5): 2, (1, 0): 4, (1, 1): 4, (1, 2): 0, (1, 3): 0, (1, 5): 0, (1, 7): 2, (1, 10): 1, (1, 20): 2, (1, 22): 0, (1, 30): 4, (4, 18): 0, (2, 2): 5, (2, 3): 5, (2, 4): 5, (2, 5): 0, (2, 7): 1, (2, 8): 1, (3, 3): 0, (3, 6): 3, (3, 14): 4, (3, 15): 5, (7, 0): 6, (7, 2): 11}
STRINGS = {(6, 1), (6, 3), (4, 16), (4, 17)}

def parse(data):
    if data[:8] != b'CSR1.00\x00':
        raise ValueError('invalid signature')
    hs = struct.unpack_from('<I', data, 8)[0]
    if not 12 <= hs <= len(data) or (hs - 12) % 8:
        raise ValueError('invalid header')
    pairs = [struct.unpack_from('<II', data, i) for i in range(12, hs, 8)]
    labels = dict(pairs)
    if len(labels) != len(pairs):
        raise ValueError('duplicate labels')
    records = []
    pos = hs
    while pos < len(data):
        start = pos
        op = tuple(data[pos:pos + 2])
        pos += 2
        rec = {'index': len(records), 'offset': start, 'relative': start - hs, 'op': op}
        if op in STRINGS:
            if op == (4, 17):
                rec['flag'] = data[pos]
                pos += 1
            rec['text_start'] = pos
            end = data.index(0, pos)
            rec['text'] = data[pos:end].decode('utf-8', 'strict')
            if any((ord(c) < 32 and c != '\x01' for c in rec['text'])):
                raise ValueError(f'unknown text control at {start:#x}')
            rec['text_end'] = end
            pos = end + 1
            if op == (4, 17):
                rec['target'] = struct.unpack_from('<I', data, pos)[0]
                pos += 4
        elif op in WIDTHS:
            width = WIDTHS[op]
            payload = data[pos:pos + width]
            if len(payload) != width:
                raise ValueError('truncated payload')
            pos += width
            rec['payload'] = payload.hex()
            if op == (6, 0):
                rec['name_id'] = payload[0]
            if op in {(6, 2), (1, 0), (1, 1)}:
                rec['target'] = struct.unpack('<I', payload)[0]
            if op == (7, 2):
                rec['target'] = struct.unpack_from('<I', payload, 7)[0]
        else:
            raise ValueError(f'unknown command {op} at {start:#x}; next {data[start:start + 20].hex()}')
        rec['end'] = pos
        rec['raw'] = data[start:pos].hex()
        records.append(rec)
    if pos != len(data):
        raise ValueError('cursor beyond end')
    boundaries = {r['relative']: r for r in records}
    for key, offset in pairs:
        rec = boundaries.get(offset)
        if rec is None or rec['op'] != (6, 2) or rec['target'] != key:
            raise ValueError(f'invalid label {key} -> {offset:#x}')
    for rec in records:
        if rec['op'] in {(1, 0), (1, 1), (4, 17), (7, 2)} and rec['target'] not in labels:
            raise ValueError(f"undefined target {rec['target']}")
    return (records, labels)

def rewrite(data, texts):
    """Rebuild only strings and label-relative offsets. Assert complete inverse."""
    records, labels = parse(data)
    hs = struct.unpack_from('<I', data, 8)[0]
    out = bytearray(data[:hs])
    new_offsets = {}
    for rec in records:
        new_offsets[rec['relative']] = len(out) - hs
        if rec['index'] in texts:
            assert 'text' in rec
            target = texts[rec['index']]
            assert '\x00' not in target
            out.extend(data[rec['offset']:rec['text_start']])
            out.extend(target.encode('utf-8'))
            out.extend(data[rec['text_end']:rec['end']])
        else:
            out.extend(bytes.fromhex(rec['raw']))
    for i in range(12, hs, 8):
        old = struct.unpack_from('<I', data, i + 4)[0]
        struct.pack_into('<I', out, i + 4, new_offsets[old])
    again, new_labels = parse(bytes(out))
    assert len(again) == len(records) and set(labels) == set(new_labels)
    for orig, new in zip(records, again):
        assert orig['op'] == new['op']
        if 'text' not in orig:
            assert orig['raw'] == new['raw']
        else:
            assert new['text'] == texts.get(orig['index'], orig['text'])
            assert new.get('flag') == orig.get('flag') and new.get('target') == orig.get('target')
    return bytes(out)
if __name__ == '__main__':
    counts = collections.Counter()
    summary = []
    all_records = {}
    for path in sorted((WORK / 'romfs/Data/StreamingAssets/csr').glob('*.CSR')):
        try:
            data = path.read_bytes()
            records, labels = parse(data)
            assert rewrite(data, {r['index']: r['text'] for r in records if 'text' in r}) == data
            counts.update((r['op'] for r in records))
            all_records[path.name] = records
            summary.append({'file': path.name, 'commands': len(records), 'labels': len(labels), 'texts': sum(('text' in r for r in records)), 'inverse_identical': True})
        except Exception as exc:
            print(path.name, str(exc))
    print('parsed', len(summary), 'files; ops', counts)
    (WORK / 'strict_csr_records.json').write_text(json.dumps(all_records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (WORK / 'strict_csr_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
