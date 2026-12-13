"""Strict CSR1.00 widths and English display rules for Byakko-tai US v0."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from vinculum_csr import STRING_OPS, WIDTHS as BASE_WIDTHS, verify_flow
WIDTHS = dict(BASE_WIDTHS)
WIDTHS.update({(2, 2): 3, (2, 3): 3, (2, 4): 3, (2, 6): 3, (3, 10): 4, (6, 4): 0})
NAMES = {0: '', 1: 'Mineji Sakai', 2: 'Matahachi Ito', 3: 'Gisaburo Shinoda', 4: 'Chitose Kanome', 5: 'Kotaro Saitani', 6: 'Narihira Agatsuma', 7: 'Chisato Kanome', 8: 'Towako Yamamoto', 9: 'Senryu Kanome', 10: '???', 11: 'Student 1', 12: 'Student 2', 13: 'Student 3', 14: 'Student 4', 15: 'Chief', 16: 'Ryojun Matsumoto', 17: 'Manager', 18: 'Kuma', 19: 'Ronin', 20: 'Lady-in-waiting', 21: 'Father', 22: 'Photographer', 23: 'Manservant', 24: 'Manservant 1', 25: 'Manservant 2', 26: 'Spy 1', 27: 'Toshizo Hijikata', 28: 'New government army, man', 29: 'Commander', 30: 'Infantry', 31: 'Infantry 1', 32: 'Infantry 2', 33: 'Infantry 3', 34: 'Infantry 4', 35: 'Boy', 36: 'Girl', 37: 'Mother', 38: 'Master of Kagemachaya', 39: 'Wounded soldier', 40: 'Mitsuki', 41: 'Corps officer', 42: 'Corps officer 1', 43: 'Corps officer 2', 44: 'Corps officer 3', 45: 'Corps officer 4', 46: 'Corps officer 5', 47: 'Physician', 48: 'Ryoma Sakamoto', 49: 'Ume', 50: 'Kotaro', 51: 'Chisato', 52: 'Subordinate', 53: 'Chisato Saitani', 55: 'Palanquin ( for carrying people ) shop', 56: 'Orphan, girl', 57: 'Nagahisa Yamamoto', 58: 'Matahachi', 59: 'Shinsen-gumi Squad', 61: 'Storyteller'}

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
        if pos + 2 > len(data):
            raise ValueError('truncated command opcode')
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
                raise ValueError('truncated command payload')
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
            raise ValueError('undefined jump or selection target')
    return (records, labels)

def clean_text(text):
    return text.replace('\x01', ' ')

def render(text, name_id, thought=False):
    name = NAMES[name_id]
    if name_id not in {0, 61}:
        left, right = ('(', ')') if thought else ('"', '"')
        text = left + text + right
    return name + text if name else text
