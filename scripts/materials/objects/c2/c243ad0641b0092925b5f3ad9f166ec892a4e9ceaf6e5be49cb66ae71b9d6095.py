# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""CSR1.00 byte-parameter variant and visible name table for Spiral Memoria."""
import struct
from vinculum_csr import STRING_OPS, WIDTHS as BASE_WIDTHS, verify_flow
WIDTHS = dict(BASE_WIDTHS)
WIDTHS.update({(2, 2): 3, (2, 3): 3, (2, 4): 3, (2, 6): 3})
NAMES = {0: '', 1: '大河内 壮介', 2: '南方 隼人', 3: '湯川 数馬', 4: '岡崎 凛', 10: 'アナウンサー', 11: 'ウェイター', 12: 'おじさん', 13: 'フロント係', 14: '看護師１', 15: '看護師２', 16: '関西弁の男', 17: '館長', 18: '橘', 19: '教師', 20: '近所のおばさん', 21: '研究員', 22: '研究員１', 23: '研究員２', 24: '黒いスーツの男', 25: '黒いスーツの男１', 26: '黒いスーツの男２', 27: '若い女性', 28: '若い男性', 29: '女１', 30: '女子生徒１', 31: '女子生徒２', 32: '女子生徒３', 33: '女子生徒４', 34: '女子生徒５', 35: '女子生徒６', 36: '女子大生１', 37: '女子大生２', 38: '女性', 39: '女性客', 40: '少女', 41: '少女の父', 42: '少女の母', 43: '窓口係', 44: '村人１', 45: '大河内のメール', 46: '担任教諭', 47: '男１', 48: '男の子', 49: '男子生徒', 50: '男子生徒１', 51: '男子生徒２', 52: '男子大学生１', 53: '男子大学生２', 54: '湯川のメール', 55: '南方の母', 56: '南方一家', 57: '南方 可奈子', 58: '南方兄妹', 59: '南方 行雄', 60: '南方 剛', 61: '南方 哲夫', 62: '白衣の男', 63: '白衣を着た謎の男', 64: '母のメール', 65: '友人Ａ', 66: '養護教諭', 67: '老紳士', 90: '朝永 未来', 91: '未来の父', 92: '未来の母', 99: '？？？'}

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
