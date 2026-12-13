"""金色のコルダ オクターヴ (Switch) 全文本提取器 v2
- CDAR 容器 (DATA.BIN)
- 文本记录: 04 <u16 len> <cp932 bytes> 00
- close 标记 1e f9 07 87 4c  (记录后无 close = 独立行)
- 消息边界 1e 8b 05 24 22    (出现在记录间隙 -> 新消息框)
- 名字插入块 1e cf 02 1e 0a 后跟 02/1e 5B 指令链
- 采用「文本记录驱动」扫描, 不依赖指令长度 => 不会失步
"""
import struct, re, os, sys, collections
CLOSE = b'\x1e\xf9\x07\x87L'
BOUND = b'\x1e\x8b\x05$"'
INS = b'\x1e\xcf\x02\x1e\n'
VAR_TEXT = {848300007: 'かなで', 32112979: 'かなで', 30081338: '小日向', 592447101: '小日向かなで'}
INS_CONSTS = {357565538, 452527468, 224723954, 332661948, 26345727, 0, 1, 2, 3}
PLACEHOLDER = '〓'

class CDAR:

    def __init__(self, path):
        self.f = open(path, 'rb')
        head = self.f.read(16)
        assert head[:4] == b'CDAR', 'not CDAR'
        self.unk1, self.count, self.unk2 = struct.unpack_from('<III', head, 4)
        base = 16 + self.count * 4
        self.f.seek(base)
        et = self.f.read(12 * self.count)
        self.entries = [struct.unpack_from('<III', et, 12 * i) for i in range(self.count)]
        self.base = base

    def data(self, i):
        o, ds, s = self.entries[i]
        self.f.seek(o)
        return self.f.read(s)

def valid_record(b, i):
    n = len(b)
    if i + 3 > n or b[i] != 4:
        return None
    ln = struct.unpack_from('<H', b, i + 1)[0]
    if ln < 2 or ln > 2000:
        return None
    e = i + 3 + ln
    if e > n or b[e - 1] != 0:
        return None
    body = b[i + 3:e - 1]
    if b'\x00' in body:
        return None
    if any((x < 32 and x != 10 for x in body)):
        return None
    try:
        t = body.decode('cp932')
    except Exception:
        return None
    return (i, e, t)

def find_records(b):
    out = []
    i = 0
    n = len(b)
    while i < n - 3:
        if b[i] == 4:
            r = valid_record(b, i)
            if r:
                out.append(r)
                i = r[1]
                continue
        i += 1
    return out

def parse_inserts(gap):
    """在 gap 中查找名字插入块, 返回文本片段列表"""
    res = []
    pos = 0
    while True:
        k = gap.find(INS, pos)
        if k < 0:
            break
        p = k + len(INS)
        parts = []
        while p + 5 <= len(gap) and gap[p] in (2, 30):
            op = gap[p]
            val = struct.unpack_from('<I', gap, p + 1)[0]
            if op == 2 and val in INS_CONSTS:
                pass
            elif op == 2 or (op == 30 and val == 848300007):
                parts.append((op, val))
            p += 5
        s = ''
        for op, val in parts:
            s += VAR_TEXT.get(val, PLACEHOLDER)
        if s:
            res.append(s)
        pos = p if p > k else k + 1
    return res

def unresolved_of(gap):
    out = []
    pos = 0
    while True:
        k = gap.find(INS, pos)
        if k < 0:
            break
        p = k + len(INS)
        while p + 5 <= len(gap) and gap[p] in (2, 30):
            op = gap[p]
            val = struct.unpack_from('<I', gap, p + 1)[0]
            if op == 2:
                if val not in INS_CONSTS and val not in VAR_TEXT:
                    out.append((op, val))
            elif val == 848300007:
                pass
            p += 5
        pos = p if p > k else k + 1
    return out

def jp_ratio(t):
    if not t:
        return 0.0
    jp = sum((1 for ch in t if '\u3040' <= ch <= 'ヿ' or '一' <= ch <= '鿿' or '\u3000' <= ch <= '〿' or ('！' <= ch <= '｠') or (ch in '─―…‥')))
    return jp / len(t)

def clean(s):
    s = s.replace('\u3000\n', '\n').replace('\n\u3000', '\n')
    return s.replace('\n', '')
RE_NOISE = [re.compile('^イベント・'), re.compile('^回想録[0-9０-９]+$'), re.compile('^配信イベント[0-9０-９]*$'), re.compile('^札[0-9０-９]+$'), re.compile('^(ダミー|仮|予備|テスト)$'), re.compile('フラグ$'), re.compile('^[0-9A-Za-z_\\-]+$'), re.compile('^[！？…、。\\s]+$')]

def is_noise(t):
    return any((r.search(t) for r in RE_NOISE))

def process(b):
    recs = find_records(b)
    msgs = []
    cur = []
    unres = []
    for i, (s, e, t) in enumerate(recs):
        gstart = recs[i - 1][1] if i > 0 else 0
        gap = b[gstart:s]
        if BOUND in gap:
            pre, post = gap.split(BOUND, 1)
            for x in parse_inserts(pre):
                cur.append(x)
            if cur:
                msgs.append(''.join(cur))
                cur = []
            for x in parse_inserts(post):
                cur.append(x)
            unres += unresolved_of(gap)
        else:
            for x in parse_inserts(gap):
                cur.append(x)
            unres += unresolved_of(gap)
        cur.append(t)
        after = b[e:recs[i + 1][0]] if i + 1 < len(recs) else b''
        if not after.startswith(CLOSE):
            msgs.append(''.join(cur))
            cur = []
    if cur:
        msgs.append(''.join(cur))
    return (msgs, recs, unres)

def main():
    data_path, out_path = (sys.argv[1], sys.argv[2])
    c = CDAR(data_path)
    lines = []
    n_ent = 0
    all_unres = collections.Counter()
    total_recs = 0
    for i in range(c.count):
        b = c.data(i)
        if len(b) < 8 or len(b) > 33554432:
            continue
        msgs, recs, unres = process(b)
        if not recs:
            continue
        total_recs += len(recs)
        kept = []
        for m in msgs:
            m2 = clean(m)
            if not m2:
                continue
            if jp_ratio(m2) < 0.3 and (not re.search('[\\u3040-\\u30ff\\u4e00-\\u9fff]', m2)):
                continue
            if is_noise(m2):
                continue
            kept.append(m2)
        if not kept:
            continue
        n_ent += 1
        lines.extend(kept)
        for k, v in unres:
            all_unres[k, v] += 1
    with open(out_path, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'entries_with_text={n_ent} lines={len(lines)} total_records={total_recs}')
    print('== 未解析插入值(前50) ==')
    for (op, v), n in all_unres.most_common(50):
        print(f'  {op:02x} 0x{v:08x} x{n}')
if __name__ == '__main__':
    main()
