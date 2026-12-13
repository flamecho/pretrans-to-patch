"""遥かなる時空の中で Ultimate —— 最终生成器 v7.

相对 v5/v6 的修正（本轮）：
  * 数据源换成 h1_msgs6.pkl：提取器修好了两处 bug
      - 0x07/0x0b/0x08/0x09/0x0a 曾经被当成 2 字节指令整段吞掉（丢标点）
      - 外层帧扫描没有跳过 77/76/7e 的参数，"77 7c 1c" 被误读成 msgid 0x7C1C
  * 标点定案：0x07=。 0x0b=？ 0x08=「 0x09=」 0x0a=行内换行(丢弃) 0x06=、
  * 0x6C XX = 2 字节控制码（输出为空，由同句变体法确证）
  * 0x6A = 消息尾控制（丢弃）
  * 删除已被证伪的 "0x6C = 词宏" 规则
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, pickle, sys, bisect
from collections import defaultdict, Counter
SRC = _ptp_config.value('input_5951b6a59f')
OUT = _ptp_config.value('input_2a94dc1897')
AUD = _ptp_config.value('input_ee0e8cd556')
NONDIALOG = {8192, 16640, 38928, 40960}
NAMEFORM = {1: '元宮', 2: 'あかね', 3: '元宮あかね', 4: '元宮あかね'}
NAME_DEFAULT = 'あかね'
MACRO = {92: '申', 94: '真', 95: '神', 98: '話', 100: '仕', 109: '確', 111: '思い出', 113: '子', 115: '行', 96: '伝', 99: '若', 112: '恥'}
REPL = {33168: '！？', 33169: '！！', 33170: '？？'}
LOOK_NEXT = {123: {'ク': 'ボ', '当': '本', '気': '元'}, 105: {'泉': '永', '麟': '麒'}, 101: {'し': '申'}}
PARTNER = '【同行者】'
SLOT = '\x01'
VAR = '〓'
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {p + 1: c for p, c in pos.items()}
OFF = {14: 270, 15: 271, 16: 272, 17: 273, 18: 274}
for c in range(19, 32):
    OFF[c] = 274
for c in range(33, 87):
    OFF[c] = 273
OFF[87] = 274
OFF[88] = 276
OFF[89] = 276
TABLE = {c: GP.get(c + o) for c, o in OFF.items()}
SPECIAL = {6: '、', 7: '。', 8: '「', 9: '」', 11: '？', 12: 'ー', 13: '…'}
BRACKET = {4: '（', 5: '）'}
DROP1 = {0, 1, 2, 3, 10, 32, 90, 91, 97, 102, 106, 114, 120, 125, 127, 128}
DROP2B = {108, 110}
VAR3 = {121}
DROP2 = set(range(160, 256)) | {253, 254}
VAR1 = set()

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def load_vtable():
    import struct
    sys.path.insert(0, _ptp_config.value('input_3f7fc18a7c'))
    from cdarx import CDAR
    c = CDAR(_ptp_config.value('input_6575d1e6b1'))
    d = c.data(1110)
    offs = []
    i = 2
    while i + 1 < len(d):
        v = struct.unpack_from('<H', d, i)[0]
        if offs and v <= offs[-1]:
            break
        offs.append(v)
        i += 2

    def head(seg):
        parts = seg.split(b'\n')
        h = parts[0]
        k = 1
        while k < len(parts) and parts[k].startswith(b' '):
            h += parts[k].lstrip(b' ')
            k += 1
        return decode(h)[0]
    terms = [head(d[offs[k]:offs[k + 1]]) for k in range(len(offs) - 1)]
    terms.append(head(d[offs[-1]:].rstrip(b'\x00')))
    return terms

def decode(b, partner=None):
    out = []
    m = 0
    n = len(b)
    unk = []
    pv = False
    while m < n:
        x = b[m]
        if x in (122, 116):
            out.append(partner if partner else SLOT)
            m += 2 if m + 1 < n else 1
            pv = True
            continue
        if x in VAR3:
            out.append(VAR)
            m += 3 if m + 2 < n else 2 if m + 1 < n else 1
            pv = True
            continue
        if x == 126:
            if m + 1 < n:
                idx = b[m + 1]
                out.append(VTK.get(idx) or (VT[idx] if idx < len(VT) else VAR))
                m += 3 if m + 2 < n else 2
                pv = True
                continue
            out.append(VAR)
            m += 1
            pv = True
            continue
        if x == 103:
            nf = b[m + 1] if m + 1 < n else None
            if nf in NAMEFORM:
                out.append(NAMEFORM[nf])
                m += 2
                pv = True
                continue
            out.append(NAME_DEFAULT)
            m += 1
            pv = True
            continue
        if x in BRACKET:
            if not pv:
                out.append(BRACKET[x])
            m += 1
            pv = False
            continue
        if x in DROP2B:
            m += 2 if m + 1 < n else 1
            pv = False
            continue
        if x in LOOK_NEXT:
            if m + 1 < n:
                y = b[m + 1]
                if is_lead(y) and m + 2 < n:
                    try:
                        nxt = b[m + 1:m + 3].decode('cp932')
                    except Exception:
                        nxt = None
                    if nxt and nxt in LOOK_NEXT[x]:
                        out.append(LOOK_NEXT[x][nxt])
                        m += 1
                        pv = False
                        continue
                else:
                    nxt = TABLE.get(y) or SPECIAL.get(y)
                    if nxt in LOOK_NEXT[x]:
                        out.append(LOOK_NEXT[x][nxt])
                        m += 1
                        pv = False
                        continue
            m += 1
            pv = False
            continue
        if x in MACRO:
            out.append(MACRO[x])
            m += 1
            pv = False
            continue
        if is_lead(x):
            if m + 1 < n:
                try:
                    pair = b[m:m + 2]
                    out.append(REPL.get(pair[0] << 8 | pair[1]) or pair.decode('cp932'))
                    m += 2
                    pv = False
                    continue
                except Exception:
                    pass
            m += 1
            pv = False
            continue
        if x in DROP1:
            m += 1
            pv = False
            continue
        if x in SPECIAL:
            out.append(SPECIAL[x])
            m += 1
            pv = False
            continue
        if x in TABLE and TABLE[x]:
            out.append(TABLE[x])
            m += 1
            pv = False
            continue
        if x in VAR1:
            out.append(VAR)
            m += 1
            pv = False
            continue
        if x in DROP2:
            m += 1
            pv = False
            continue
        unk.append(x)
        out.append('▩')
        m += 1
        pv = False
    return (''.join(out), unk)
VT = []
try:
    VT = load_vtable()
except Exception as _e:
    print('VTABLE FAILED', _e)
try:
    sys.path.insert(0, _ptp_config.value('input_785f513422'))
    from vtk import VTK
except Exception as _e:
    print('VTK FAILED', _e)
    VTK = {}

def build_lines():
    msgs = pickle.load(open(SRC, 'rb'))
    out = []
    unkall = Counter()
    dropped = 0
    for mid, b in msgs:
        if mid in NONDIALOG:
            continue
        m = 0
        hi = 0
        while m < len(b):
            x = b[m]
            if is_lead(x):
                m += 2
                continue
            if x in VAR3 or x == 126:
                m += 3
                continue
            if x >= 160:
                hi += 1
            m += 1
        if hi >= 2:
            dropped += 1
            continue
        s, unk = decode(b)
        s = s.strip()
        if not s:
            continue
        for u in unk:
            unkall[u] += 1
        out.append(s)
    print('dropped table-like msgs:', dropped)
    print('unresolved codes:', sorted((('%02x' % k, v) for k, v in unkall.items())))
    print('  total unresolved occurrences:', sum(unkall.values()))
    return out

def main():
    lines = build_lines()
    n = len(lines)
    assign = {}
    src = {}
    log = []
    a1 = [i for i, l in enumerate(lines) if SLOT in l and '今日は私の物忌み' in l]
    a2 = [i for i, l in enumerate(lines) if l == '（き、気まずい…）']
    a3 = [i for i, l in enumerate(lines) if l == SLOT]
    G = sorted(set(a1) | set(a2) | set(a3))
    print('anchors: 物忌み=%d  気まずい=%d  整行占位=%d' % (len(a1), len(a2), len(a3)))

    def nextG(x):
        for g in G:
            if g > x:
                return g
        return n

    def put(i, name, why):
        if SLOT in lines[i] and i not in assign:
            assign[i] = name
            src[i] = why
    if len(a1) == 8:
        for k, a in enumerate(a1):
            for i in range(a, min(nextG(a), n)):
                put(i, HA[k], 'EV1物忌み块%d' % k)
        log.append('EV1 物忌み x8 -> 頼久..泰明')

    def fujihime_start(a):
        for j in range(a + 1, min(a + 41, n)):
            if '神子様' in lines[j]:
                return j - 1
        return min(a + 16, n - 1)
    evs = [a2[k:k + 8] for k in range(0, len(a2) - 7, 8)]
    prev_hi = None
    for ei, ev in enumerate(evs):
        if len(ev) != 8:
            log.append('EV-kimazui#%d skipped (%d anchors)' % (ei, len(ev)))
            continue
        hi = None
        for k, a in enumerate(ev):
            lo = ev[k - 1] if k > 0 else prev_hi if prev_hi is not None else max(0, a - 60)
            hi = a if k < 7 else fujihime_start(a)
            for i in range(lo + 1, hi + 1):
                put(i, HA[k], 'EVフリートーク#%d 块%d' % (ei, k))
        prev_hi = hi
        log.append('EV-kimazui#%d x8 -> 頼久..泰明' % ei)
    if len(a3) == 8:
        for k, a in enumerate(a3):
            for i in range(a, min(nextG(a), n)):
                put(i, HA[k], 'EV7 八葉の務め 块%d' % k)
        log.append('EV7 standalone x8 -> 頼久..泰明')
    bykey = defaultdict(list)
    for i, l in enumerate(lines):
        if SLOT in l:
            bykey[l].append(i)
    exact8 = 0
    for key, idxs in bykey.items():
        if len(idxs) != 8:
            continue
        gaps = [idxs[j + 1] - idxs[j] for j in range(7)]
        if max(gaps) > 140:
            continue
        exact8 += 1
        for k, i in enumerate(idxs):
            put(i, HA[k], '同句8次·第%d个' % (k + 1))
    log.append('slot-ordinal: %d 个「恰好出现8次」的句式' % exact8)
    keys = sorted(assign)
    for i, l in enumerate(lines):
        if SLOT in l and i not in assign:
            p = bisect.bisect_left(keys, i)
            cand = []
            if p > 0:
                cand.append((i - keys[p - 1], assign[keys[p - 1]]))
            if p < len(keys):
                cand.append((keys[p] - i, assign[keys[p]]))
            if cand:
                cand.sort()
                if cand[0][0] <= 60:
                    put(i, cand[0][1], '就近推定(距%d)' % cand[0][0])
    for i, nm in assign.items():
        lines[i] = lines[i].replace(SLOT, nm)
    for i in range(n):
        if SLOT in lines[i]:
            lines[i] = lines[i].replace(SLOT, PARTNER)
    with io.open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    o = ['=== 遥か Ultimate：同行者变量（0x7A / 0x74）回填对照表 ===', '']
    o.append('机制：本作「フリートーク／物忌み」循环把同一段台词按 八葉 固定顺复制 8 份，')
    o.append('      顺序 = 頼久→天真→イノリ→詩紋→鷹通→友雅→永泉→泰明，变量由引擎按当前同行者填。')
    o.append('')
    o.append('回填依据（按可信度）：')
    o.append('  A 同句 8 次：同一句占位台词在一事件内恰好出现 8 次 → 第 k 次 = 第 k 位八葉（最强）')
    o.append('  B 锚点区间："き、気まずい…～"(x40=5事件x8)、"今日は私の物忌み"(x8)、整行占位(x8)')
    o.append('  C 就近推定：其余占位取最近的已定块（距离 ≤60 行）')
    o.append('')
    o.extend(log)
    o.append('')
    o.append('共回填 %d 处；最终仍保留【同行者】%d 行。' % (len(assign), sum((1 for l in lines if PARTNER in l))))
    o.append('')
    o.append('--- 明细 ---')
    o.append('%8s  %-4s  %-22s %s' % ('行号', '人名', '依据', '正文'))
    for i in sorted(assign):
        o.append('%8d  %-4s  %-22s %s' % (i + 1, assign[i], src.get(i, ''), lines[i][:70]))
    o.append('')
    o.append('--- 仍未定（保留【同行者】）---')
    for i, l in enumerate(lines):
        if PARTNER in l:
            o.append('%8d  %s' % (i + 1, l[:80]))
    with io.open(AUD, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(o) + '\n')
    print('lines', n, 'chars', sum((len(x) for x in lines)))
    print('filled', len(assign), 'left', sum((1 for l in lines if PARTNER in l)))
    print('lines with 〓:', sum((1 for l in lines if VAR in l)))
    print('\n'.join(log))
    print('written', OUT)
    print('written', AUD)
HA = ['頼久', '天真', 'イノリ', '詩紋', '鷹通', '友雅', '永泉', '泰明']
if __name__ == '__main__':
    main()
