import _ptp_source_config_b7539fcd08 as _ptp_config
import struct

def choices(data):
    count = struct.unpack_from('<I', data)[0]
    pos = 4
    records = []
    for i in range(count):
        header = data[pos:pos + 48]
        pos += 48
        assert len(header) == 48
        record_id, n = struct.unpack_from('<II', header)
        assert n <= 5, (i, n, pos)
        strings = []
        for j in range(n):
            length, pad = struct.unpack_from('<II', data, pos)
            pos += 8
            assert pad == -length % 4
            raw = data[pos:pos + length]
            text = raw.decode('utf8')
            pos += length
            assert data[pos:pos + pad] == b'\x00' * pad
            pos += pad
            strings.append({'index': j, 'text': text, 'original_bytes': length})
        records.append({'record': i, 'id': record_id, 'header_hex': header.hex(), 'strings': strings})
    assert pos == len(data), (pos, len(data))
    return records

def build_choices(records):
    output = bytearray(struct.pack('<I', len(records)))
    for r in records:
        output += bytes.fromhex(r['header_hex'])
        for s in r['strings']:
            raw = s['text'].encode('utf8')
            pad = -len(raw) % 4
            output += struct.pack('<II', len(raw), pad) + raw + b'\x00' * pad
    return bytes(output)

def storyflow(data):
    count = struct.unpack_from('<I', data)[0]
    assert len(data) == 4 + 60 * count
    result = []
    for i in range(count):
        off = 4 + i * 60 + 44
        raw = data[off:off + 16]
        text = raw.split(b'\x00', 1)[0].decode('utf8')
        result.append({'index': i, 'offset': off, 'text': text})
    return result
if __name__ == '__main__':
    from pathlib import Path
    import json
    work = Path(_ptp_config.value('input_0a2c07bf4a'))
    for r in choices((work / 'original_CHOICE.BIN').read_bytes()):
        print(r['record'], r['id'], [s['text'] for s in r['strings']])
    print('STORYFLOW', sorted(set((r['text'] for r in storyflow((work / 'original_STORYFLOW.BIN').read_bytes())))))
