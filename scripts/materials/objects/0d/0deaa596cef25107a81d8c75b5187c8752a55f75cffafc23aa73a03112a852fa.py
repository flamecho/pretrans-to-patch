"""CSR1.00 byte-parameter variant and visible name table for Spiral Memoria."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2dadb9e81 as _ptp_config
import struct
from vinculum_csr import STRING_OPS, WIDTHS as BASE_WIDTHS, verify_flow
WIDTHS = dict(BASE_WIDTHS)
WIDTHS.update({(2, 2): 3, (2, 3): 3, (2, 4): 3, (2, 6): 3})
NAMES = _ptp_config.value('names_5d25daf502')

def parse(data):
    if data[:8] != b'CSR1.00\x00':
        raise ValueError('not CSR1.00')
    header_size = struct.unpack_from('<I', data, 8)[0]
    if not 12 <= header_size <= len(data) or (header_size - 12) % 8:
        raise ValueError('invalid CSR header')
    labels = dict((struct.unpack_from('<II', data, i) for i in range(12, header_size, 8)))
    if len(labels) != (header_size - 12) // 8:
        raise ValueError('duplicate label in header')
    records = []
    pos = header_size
    while pos < len(data):
        start = pos
        op = tuple(data[pos:pos + 2])
        pos += 2
        rec = {'offset': start, 'relative': start - header_size, 'op': list(op)}
        if op in STRING_OPS:
            if op == (4, 17):
                rec['flag'] = data[pos]
                pos += 1
            end = data.index(0, pos)
            rec['text'] = data[pos:end].decode('utf-8', 'strict')
            if any((ord(c) < 32 and c != '\x01' for c in rec['text'])):
                raise ValueError('unknown inline text control')
            pos = end + 1
            if op == (4, 17):
                rec['target'] = struct.unpack_from('<I', data, pos)[0]
                pos += 4
        elif op in WIDTHS:
            width = WIDTHS[op]
            payload = data[pos:pos + width]
            pos += width
            if len(payload) != width:
                raise ValueError('truncated CSR command')
            rec['payload'] = payload.hex()
            if op == (6, 0):
                rec['name_id'] = payload[0]
            if op in {(6, 2), (1, 0), (1, 1)}:
                rec['target'] = struct.unpack('<I', payload)[0]
            if op == (7, 2):
                rec['target'] = struct.unpack_from('<I', payload, 7)[0]
        else:
            raise ValueError(f'unknown CSR command {op} at {start:#x}')
        rec['end'] = pos
        records.append(rec)
    boundaries = {r['relative']: r for r in records}
    for key, offset in labels.items():
        rec = boundaries.get(offset)
        if rec is None or rec['op'] != [6, 2] or rec['target'] != key:
            raise ValueError('invalid label table reference')
    for rec in records:
        if tuple(rec['op']) in {(1, 0), (1, 1), (4, 17), (7, 2)} and rec['target'] not in labels:
            raise ValueError('undefined jump or choice target')
    return (records, labels)

def clean_text(text):
    return text.replace('\x01\u3000', '').replace('\x01', '')
