"""Substitution solver v3 — strict bijection, confidence-locked core."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, sys
from collections import Counter, defaultdict
LM = pickle.load(open(_ptp_config.value('input_0554f4d1ad'), 'rb'))
BI, UNI, TOT = (LM['bi'], LM['uni'], LM['tot'])
msgs = pickle.load(open(_ptp_config.value('input_cdb1f12491'), 'rb'))
mapH = pickle.load(open(_ptp_config.value('input_a865a504c1'), 'rb'))['mapping']
t2768 = pickle.load(open(_ptp_config.value('input_c280a2b467'), 'rb'))['t2768']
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
        Lc[v][t[i - 1][1] if i > 0 else 0] += 1
        Rc[v][t[i + 1][1] if i + 1 < n else 0] += 1
codes = sorted(cnt, key=lambda c: -cnt[c])
CAND = [t2768[i] for i in range(75, 165) if not t2768[i].startswith('\x00')]
CAND += list('、。！？…「」『』（）ー～・：；／')
CAND += list('0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')
CAND = list(dict.fromkeys(CAND))
N = len(CAND)
ALPHA = 0.02
_uc = {}

def unip(c):
    if c not in _uc:
        _uc[c] = math.log((UNI.get(c, 0) + ALPHA) / (TOT + ALPHA * N))
    return _uc[c]
_bc = {}

def lpc(a, b):
    k = (a, b)
    if k not in _bc:
        _bc[k] = math.log((BI.get(k, 0) + ALPHA) / (UNI.get(a, 0) + ALPHA * N))
    return _bc[k]
assign = {}
used = {}
conf = {}
for c in codes:
    if c in mapH:
        assign[c] = mapH[c]
        used[mapH[c]] = c
        conf[c] = 'H'
T_seed = [t2768[i] for i in range(75, 165)]
for i, c in enumerate(range(14, 14 + len(T_seed))):
    ch = T_seed[i]
    if c not in assign and ch and (not ch.startswith('\x00')) and (ch not in used):
        assign[c] = ch
        used[ch] = c
        conf[c] = 'S'

def resolve(tok, a):
    return tok if isinstance(tok, str) else a.get(tok, '\x00')

def score(c, ch, a):
    s = 0.0
    for tok, w in Lc[c].items():
        s += w * lpc(resolve(tok, a), ch)
    for tok, w in Rc[c].items():
        s += w * lpc(ch, resolve(tok, a))
    s += 3.0 * unip(ch) * 0.0
    return s
ITERS = int(sys.argv[1]) if len(sys.argv) > 1 else 8
for it in range(ITERS):
    for c in codes:
        cur = assign.get(c)
        if cur is not None:
            del used[cur]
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
            best = next((ch for ch in CAND if ch not in used), None)
        assign[c] = best
        used[best] = c
    print('iter', it, file=sys.stderr)
pickle.dump(assign, open(_ptp_config.value('input_e7a5ac673a'), 'wb'), -1)
dup = [ch for ch, k in Counter(assign.values()).items() if k > 1]
print('DUPLICATES:', dup, file=sys.stderr)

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
    if shown >= 20:
        break
