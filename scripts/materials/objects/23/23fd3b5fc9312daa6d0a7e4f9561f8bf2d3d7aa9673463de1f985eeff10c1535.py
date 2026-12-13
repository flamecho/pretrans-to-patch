"""Fast substitution solver.
Precompute per-code neighbor counters (left char -> count, right char -> count).
Score = sum over left-neighbors log P(ch|left) + sum over right-neighbors log P(right|ch)
where unknown neighbors are resolved through current assignment (iterated).
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, sys
from collections import Counter, defaultdict
LM = pickle.load(open(_ptp_config.value('input_5203007d3e'), 'rb'))
BI, UNI, TOT = (LM['bi'], LM['uni'], LM['tot'])
msgs = pickle.load(open(_ptp_config.value('input_ce0a0cadf1'), 'rb'))
mapH = pickle.load(open(_ptp_config.value('input_55e7e1ca92'), 'rb'))['mapping']
t2768 = pickle.load(open(_ptp_config.value('input_b6ec2f9cd2'), 'rb'))['t2768']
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
Lc = defaultdict(Counter)
Rc = defaultdict(Counter)
for t in SEQ:
    n = len(t)
    for i in range(n):
        k, v = t[i]
        if k != 'c':
            continue
        cnt[v] += 1
        ls = t[i - 1][1] if i > 0 else 0
        rs = t[i + 1][1] if i + 1 < n else 0
        Lc[v][ls] += 1
        Rc[v][rs] += 1
codes = sorted(cnt, key=lambda c: -cnt[c])
print('codes', len(codes), file=sys.stderr)
CAND = [t2768[i] for i in range(75, 165) if not t2768[i].startswith('\x00')]
CAND += list('、。！？…「」『』（）ー～・：；／')
CAND += list('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')
CAND = list(dict.fromkeys(CAND))
N = len(CAND)
ALPHA = 0.02

def lpc(first, second):
    return math.log((BI.get((first, second), 0) + ALPHA) / (UNI.get(first, 0) + ALPHA * N))
unip = {}
for c in set(list(UNI.keys()) + CAND):
    unip[c] = math.log((UNI.get(c, 0) + ALPHA) / (TOT + ALPHA * N))
assign = {}
used = set()
for c in codes:
    if c in mapH:
        assign[c] = mapH[c]
        used.add(mapH[c])
T_seed = [t2768[i] for i in range(75, 165)]
for i, c in enumerate(range(14, 14 + len(T_seed))):
    ch = T_seed[i]
    if c not in assign and ch and (not ch.startswith('\x00')) and (ch not in used):
        assign[c] = ch
        used.add(ch)
print('init', len(assign), file=sys.stderr)

def resolve(tok, a):
    return tok if isinstance(tok, str) else a.get(tok, '\x00')

def score(c, ch, a):
    s = 0.0
    for tok, w in Lc[c].items():
        lb = resolve(tok, a)
        s += w * lpc(lb, ch)
    for tok, w in Rc[c].items():
        rb = resolve(tok, a)
        s += w * lpc(ch, rb)
    return s
ITERS = int(sys.argv[1]) if len(sys.argv) > 1 else 6
for it in range(ITERS):
    for c in codes:
        cur = assign.get(c)
        if cur:
            used.discard(cur)
        else:
            cur = None
        bs = score(c, cur, assign) if cur else -1e+18
        best = cur
        for ch in CAND:
            if ch in used:
                continue
            s = score(c, ch, assign)
            if s > bs:
                bs = s
                best = ch
        if best is None:
            best = CAND[0]
        assign[c] = best
        used.add(best)
    print('iter', it, file=sys.stderr)
pickle.dump(assign, open(_ptp_config.value('input_12087aae16'), 'wb'), -1)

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
