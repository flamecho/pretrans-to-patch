"""Substitution-cipher solver for the 遥か Ultimate kana codes.
- LM: char bigram from 遥か1_v1.txt (mostly-correct Japanese)
- bijection over candidate kana/symbol chars
- iterative refinement, seeded from C0=0x0e & mapH
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, sys, random
from collections import Counter, defaultdict
LM = pickle.load(open(_ptp_config.value('input_7d87c7eab9'), 'rb'))
BI, UNI, TOT = (LM['bi'], LM['uni'], LM['tot'])
msgs = pickle.load(open(_ptp_config.value('input_660c806ad2'), 'rb'))
mapH = pickle.load(open(_ptp_config.value('input_52170b3b71'), 'rb'))['mapping']
SEQ = []
for mid, b in msgs:
    t = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                t.append(('k', b[m:m + 2].decode('cp932')))
            except Exception:
                t.append(('k', '?'))
            m += 2
            continue
        t.append(('c', x))
        m += 1
    if t:
        SEQ.append(t)
cnt = Counter()
for t in SEQ:
    for k, v in t:
        if k == 'c':
            cnt[v] += 1
codes = sorted(cnt)
print('codes', len(codes), 'total', sum(cnt.values()), file=sys.stderr)
t2768 = pickle.load(open(_ptp_config.value('input_de12c5ef3e'), 'rb'))['t2768']
CAND = [t2768[i] for i in range(75, 165) if not t2768[i].startswith('\x00')]
CAND += list('、。！？…「」『』（）ー～・：；／')
CAND += list('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz')
CAND = list(dict.fromkeys(CAND))
print('candidates', len(CAND), file=sys.stderr)
ALPHA = 0.05
N = len(CAND)

def big(b, a):
    return BI.get((b, a), 0)
L = defaultdict(list)
R = defaultdict(list)
for t in SEQ:
    n = len(t)
    for i in range(n):
        k, v = t[i]
        if k != 'c':
            continue
        ls = t[i - 1][1] if i > 0 else '\x00'
        rs = t[i + 1][1] if i + 1 < n else '\x00'
        L[v].append(ls)
        R[v].append(rs)

def score_code(code, ch, assign):
    """score of assigning ch to code, given current assignment of others."""
    s = 0.0
    for ls in L[code]:
        lb = ls if not isinstance(ls, int) else assign.get(ls, '\x00')
        s += math.log((big(lb, ch) + ALPHA) / (UNI.get(lb, 0) + ALPHA * N))
    for rs in R[code]:
        rb = rs if not isinstance(rs, int) else assign.get(rs, '\x00')
        s += math.log((big(ch, rb) + ALPHA) / (UNI.get(ch, 0) + ALPHA * N))
    return s
assign = {}
used = {}
for c in codes:
    if c in mapH:
        assign[c] = mapH[c]
        used[mapH[c]] = c
T_seed = [t2768[i] for i in range(75, 165)]
for i, c in enumerate(range(14, 14 + len(T_seed))):
    ch = T_seed[i]
    if c not in assign and ch and (not ch.startswith('\x00')) and (ch not in used):
        assign[c] = ch
        used[ch] = c
print('init assigned', len(assign), file=sys.stderr)
for it in range(int(sys.argv[1]) if len(sys.argv) > 1 else 12):
    changed = 0
    order = sorted(codes, key=lambda c: -cnt[c])
    for c in order:
        best = assign.get(c)
        bs = score_code(c, best, assign) if best else -1e+18
        if best:
            used.pop(best, None)
        for ch in CAND:
            if ch in used:
                continue
            s = score_code(c, ch, assign)
            if s > bs:
                bs = s
                best = ch
        assign[c] = best
        used[best] = c
        if best != list(assign)[0]:
            changed += 1
    print('iter %d done changed=%d' % (it, changed), file=sys.stderr)
pickle.dump(assign, open(_ptp_config.value('input_672670773c'), 'wb'), -1)

def dec(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                out.append(b[m:m + 2].decode('cp932'))
            except Exception:
                out.append('?')
            m += 2
            continue
        out.append(assign.get(x, '[%02x]' % x))
        m += 1
    return ''.join(out)
shown = 0
for mid, b in msgs:
    s = dec(b)
    if len(s) < 6:
        continue
    print(s)
    shown += 1
    if shown >= 25:
        break
