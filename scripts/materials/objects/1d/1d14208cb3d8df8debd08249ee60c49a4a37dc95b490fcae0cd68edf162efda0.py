"""v4: fill 0x7A (companion variable) positionally.

Verified block structure: each free-talk loop repeats the same dialogue once per
Hachiyou, in the order 頼久 天真 イノリ 詩紋 鷹通 友雅 永泉 泰明.

Three independent fills are combined:
  (1) slot-ordinal  : a slot line occurring exactly 8x inside one event
                      -> k-th occurrence is block k (strongest evidence)
  (2) anchor ranges : "き、気まずい…～" (block end, 40 = 5x8),
                      "今日は私の物忌み" (block start, 8),
                      standalone slot (block start, 8),
                      rescue event (8, file order)
  (3) nearest       : anything left takes the nearest assigned block
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import io, pickle, sys, bisect
from collections import defaultdict
sys.path.insert(0, _ptp_config.value('input_8b7d7c2bff'))
import emit_v3 as E
HA = ['頼久', '天真', 'イノリ', '詩紋', '鷹通', '友雅', '永泉', '泰明']
SLOT = E.SLOT
OUT = E.OUT
AUD = _ptp_config.value('input_43801a6706')

def build_lines():
    msgs = pickle.load(open(E.SRC, 'rb'))
    out = []
    for mid, b in msgs:
        if mid in E.NONDIALOG:
            continue
        m = 0
        hi = 0
        while m < len(b):
            x = b[m]
            if E.is_lead(x):
                m += 2
                continue
            if x >= 160:
                hi += 1
            m += 1
        if hi >= 3:
            continue
        s = E.decode(b)[0].strip()
        if s:
            out.append(s)
    return out
lines = build_lines()
n = len(lines)
assign = {}
src = {}
log = []
a1 = [i for i, l in enumerate(lines) if SLOT in l and '今日は私の物忌み' in l]
a2 = [i for i, l in enumerate(lines) if l == 'き、気まずい…～']
a3 = [i for i, l in enumerate(lines) if l == SLOT]
G = sorted(set(a1) | set(a2) | set(a3))

def prevG(x):
    p = -1
    for g in G:
        if g < x:
            p = g
        else:
            break
    return p

def nextG(x):
    for g in G:
        if g > x:
            return g
    return n

def put(i, name, why):
    if SLOT in lines[i]:
        assign[i] = name
        src[i] = why
if len(a1) == 8:
    for k, a in enumerate(a1):
        for i in range(a, min(nextG(a), n)):
            put(i, HA[k], 'EV1物忌み块%d' % k)
    log.append('EV1 物忌み x8 -> 頼久..泰明')

def fujihime_start(a):
    """first line after a that belongs to Fujihime's block (she says '神子様')"""
    for j in range(a + 1, min(a + 41, n)):
        if '神子様' in lines[j]:
            return j - 1
    return min(a + 16, n - 1)
evs = []
cur = []
for a in a2:
    if cur and a - cur[-1] > 50:
        evs.append(cur)
        cur = []
    cur.append(a)
if cur:
    evs.append(cur)
prev_hi = None
for ei, ev in enumerate(evs):
    if len(ev) != 8:
        log.append('EV-kimazui#%d skipped(%d)' % (ei, len(ev)))
        continue
    hi = None
    for k, a in enumerate(ev):
        lo = ev[k - 1] if k > 0 else prev_hi if prev_hi is not None else max(0, a - 60)
        hi = a if k < 7 else fujihime_start(a)
        for i in range(lo + 1, hi + 1):
            put(i, HA[k], 'EVフリートーク#%d块%d' % (ei, k))
    prev_hi = hi
    log.append('EV-kimazui#%d x8 -> 頼久..泰明' % ei)
if len(a3) == 8:
    for k, a in enumerate(a3):
        for i in range(a, min(nextG(a), n)):
            put(i, HA[k], 'EV7八葉の務め块%d' % k)
    log.append('EV7 standalone x8 -> 頼久..泰明')
ev8 = [i for i, l in enumerate(lines) if SLOT in l and 19670 <= i + 1 <= 19780]
if len(ev8) == 8:
    for k, i in enumerate(ev8):
        put(i, HA[k], 'EV8救出块%d' % k)
    log.append('EV8 rescue x8 -> 頼久..泰明')
bykey = defaultdict(list)
for i, l in enumerate(lines):
    if SLOT in l:
        bykey[l].append(i)
exact8 = 0
for key, idxs in bykey.items():
    if len(idxs) != 8:
        continue
    gaps = [idxs[j + 1] - idxs[j] for j in range(7)]
    if max(gaps) > 110:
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
                put(i, cand[0][1], '就近推定(距离%d)' % cand[0][0])
for i, nm in assign.items():
    lines[i] = lines[i].replace(SLOT, nm)
for i in range(n):
    if SLOT in lines[i]:
        lines[i] = lines[i].replace(SLOT, E.PARTNER)
with io.open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
o = ['=== 遥か Ultimate：0x7A（同行者）回填对照表 ===', '']
o.append('机制：本作「フリートーク／物忌み」循环把同一段台词按 八葉 固定顺复制 8 份，')
o.append('      顺序 = 頼久→天真→イノリ→詩紋→鷹通→友雅→永泉→泰明，0x7A 由引擎按当前同行者填。')
o.append('')
o.append('回填依据（按可信度）：')
o.append('  A 同句 8 次：同一句占位台词在一事件内恰好出现 8 次 → 第 k 次 = 第 k 位八葉（最强）')
o.append('  B 锚点区间："き、気まずい…～"(40=5事件x8)、"今日は私の物忌み"(8)、整行占位(8)、救出事件(8)')
o.append('  C 就近推定：其余占位取最近的已定块（距离 ≤60 行）')
o.append('')
o.extend(log)
o.append('')
o.append('共回填 %d 处（占位行 %d）。' % (len(assign), sum((1 for l in lines if E.PARTNER in l)) + 0))
o.append('')
o.append('--- 明细 ---')
o.append('%8s  %-4s  %-22s %s' % ('行号', '人名', '依据', '正文'))
for i in sorted(assign):
    o.append('%8d  %-4s  %-22s %s' % (i + 1, assign[i], src.get(i, ''), lines[i][:70]))
o.append('')
o.append('--- 仍未定（保留【同行者】）---')
for i, l in enumerate(lines):
    if E.PARTNER in l:
        o.append('%8d  %s' % (i + 1, l[:80]))
with io.open(AUD, 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(o) + '\n')
print('lines', n, 'filled', len(assign), 'left', sum((1 for l in lines if E.PARTNER in l)))
print('\n'.join(log))
print('written', OUT, '|', AUD)
