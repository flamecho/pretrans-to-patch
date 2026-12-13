# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Strict CSR1.00 reader for verified Vinculum Hearts command layouts."""
import collections, struct
WIDTHS = {(6, 0): 1, (6, 2): 4, (6, 4): 1, (2, 0): 2, (3, 4): 2, (3, 5): 2, (1, 0): 4, (1, 1): 4, (1, 2): 0, (1, 3): 0, (1, 5): 0, (1, 7): 2, (1, 10): 1, (1, 20): 2, (1, 22): 0, (1, 30): 4, (4, 18): 0, (2, 2): 5, (2, 3): 5, (2, 4): 5, (2, 5): 0, (2, 7): 1, (3, 3): 0, (3, 6): 3, (7, 0): 6, (7, 2): 11}
STRING_OPS = {(6, 1), (6, 3), (4, 16), (4, 17)}
NAMES = {0: '', 1: 'クライド', 2: 'マティアス', 3: 'Ａジェイ', 4: 'シリル', 5: 'キース', 6: 'レオノーレ', 7: 'アイリス', 10: 'アシュレイ', 11: 'リー', 12: 'ディミトリアス', 13: 'ティティ', 14: 'エド', 15: 'カレン', 16: '面接官', 17: '男子生徒１', 18: '男子生徒２', 19: '男子生徒３', 20: '男子生徒４', 21: '男子生徒５', 22: '女子生徒１', 23: '女子生徒２', 24: '女子生徒３', 25: '女子生徒４', 26: '女子生徒５', 27: '子猫', 28: 'ジル', 29: '美人な生徒', 30: '謎の男１', 31: '謎の男２', 32: '謎の男３', 33: '生徒たち', 34: 'ノア', 35: '雪だるま', 36: 'ウサギ', 37: '店主', 38: '黒猫', 39: 'クライド１０歳', 40: '使用人', 41: '執事', 42: 'シェフ', 43: 'フェイ', 44: 'マティアスの父', 45: 'マティアス９歳', 46: '医師', 47: 'アシュレイ１５歳', 48: 'クライド１５歳', 49: 'アーロン', 50: 'フィン', 51: 'ルカ', 52: 'ヘレナ', 53: 'ゲイリー', 54: 'ゾーイ', 55: 'Ａジェイ１０歳', 56: 'サイラス', 57: '女の子', 58: '男の子', 59: 'シリル１４歳', 60: 'Ａジェイ１６歳', 61: 'ザック', 62: 'シリルの母', 63: '隣国の第２王子', 64: '少年', 65: '情報屋', 66: '騎士', 67: 'キースの祖父', 68: 'キース１５歳', 69: '兵士１', 70: '兵士２', 71: '男性市民１', 72: '男性市民２', 73: '女性市民', 74: 'ジリアン', 75: 'リー１８歳', 76: 'キース１８歳', 77: '生徒会長', 78: 'アイリス１０歳', 79: 'みんな', 90: 'アリア', 91: '幼いアリア', 92: 'アリア１０歳', 93: 'クライド＆アリア', 94: 'Ａジェイ＆アリア', 97: '', 98: '', 99: '？？？'}

def parse(data):
    if data[:8] != b'CSR1.00\x00':
        raise ValueError('not CSR1.00')
    hs = struct.unpack_from('<I', data, 8)[0]
    if hs < 12 or hs > len(data) or (hs - 12) % 8:
        raise ValueError('invalid CSR header')
    labels = dict((struct.unpack_from('<II', data, i) for i in range(12, hs, 8)))
    if len(labels) != (hs - 12) // 8:
        raise ValueError('duplicate header label')
    records = []
    pos = hs
    while pos < len(data):
        start = pos
        op = tuple(data[pos:pos + 2])
        pos += 2
        rec = {'offset': start, 'relative': start - hs, 'op': list(op)}
        if op in STRING_OPS:
            if op == (4, 17):
                rec['flag'] = data[pos]
                pos += 1
            end = data.index(0, pos)
            raw = data[pos:end]
            pos = end + 1
            text = raw.decode('utf-8', 'strict')
            if any((ord(c) < 32 and c != '\x01' for c in text)):
                raise ValueError('unknown inline text control')
            rec['text'] = text
            if op == (4, 17):
                rec['target'] = struct.unpack_from('<I', data, pos)[0]
                pos += 4
        elif op in WIDTHS:
            width = WIDTHS[op]
            payload = data[pos:pos + width]
            pos += width
            if len(payload) != width:
                raise ValueError('truncated command')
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
            raise ValueError('undefined jump/choice target')
    return (records, labels)

def clean_text(text):
    return text.replace('\x01\u3000', '').replace('\x01', '')

def verify_flow(records):
    """Check all displayed records are reachable and carry the expected visible-name state."""
    labels = {r['target']: i for i, r in enumerate(records) if r['op'] == [6, 2]}
    choices = {}
    active = []
    for i, rec in enumerate(records):
        if rec['op'] == [4, 16]:
            active = []
        elif rec['op'] == [4, 17]:
            active.append(labels[rec['target']])
        elif rec['op'] == [4, 18]:
            if not active:
                raise ValueError('selection has no registered options')
            choices[i] = active[:]
    edges = {}
    for i, rec in enumerate(records):
        op = rec['op']
        next_row = [i + 1] if i + 1 < len(records) else []
        if op == [1, 2]:
            targets = []
        elif op == [1, 0]:
            targets = [labels[rec['target']]]
        elif op == [7, 2]:
            targets = [labels[rec['target']]] + next_row
        elif op == [4, 18]:
            targets = choices[i]
        elif op in ([1, 1], [1, 3]):
            raise ValueError('subroutine flow is not verified in this build')
        else:
            targets = next_row
        edges[i] = targets
    states = collections.defaultdict(set)
    states[0].add(None)
    todo = [0]
    while todo:
        i = todo.pop()
        rec = records[i]
        names = {rec['name_id']} if rec['op'] == [6, 0] else states[i]
        for target in edges[i]:
            before = len(states[target])
            states[target] |= names
            if len(states[target]) != before:
                todo.append(target)
    current = None
    for i, rec in enumerate(records):
        if rec['op'] == [6, 0]:
            current = rec['name_id']
        if 'text' in rec and i not in states:
            raise ValueError('unreachable text record')
        if rec['op'] in ([6, 1], [6, 3]) and states[i] != {current}:
            raise ValueError('conflicting message-name states')
    return {'reachable_texts': sum(('text' in r for r in records)), 'name_conflicts': 0}
