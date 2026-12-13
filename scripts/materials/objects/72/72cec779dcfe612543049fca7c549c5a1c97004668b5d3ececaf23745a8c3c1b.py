"""Injective SA with strong anchors derived from high frequency n-grams."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random, collections
import numpy as np
random.seed(31)
np.random.seed(31)
D = pickle.load(open(_ptp_config.value('input_d412ac1601'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = D['uni']
blocks = pickle.load(open(_ptp_config.value('input_18ae3fb31f'), 'rb'))
vidx_set = set(uni)

def toks_of(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    ch = b[m:m + 2].decode('cp932')
                    if ch in vidx_set:
                        out.append(('s', ch))
                except Exception:
                    pass
                m += 2
                continue
        out.append(('c', x))
        m += 1
    return out
cnt = collections.Counter()
for b in blocks:
    for k, t in toks_of(b):
        if k == 'c':
            cnt[t] += 1
top = [c for c in range(256) if cnt[c] >= 700]
print('codes', len(top), 'coverage %.1f%%' % (100 * sum((cnt[c] for c in top)) / sum(cnt.values())))
cands = [chr(o) for o in range(12353, 12439)] + list('、。，．・「」『』（）ー…‥！？〜～％＆\u30000123456789')
cands = [c for c in cands if c in vidx_set]
vocab = sorted({a for a, b in bi} | {b for a, b in bi} | set(uni))
vidx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)
K = len(cands)
N = len(top)
ci = {c: i for i, c in enumerate(cands)}
Ncc = np.zeros((256, 256))
R = np.zeros((256, V))
S = np.zeros((256, V))
for b in blocks:
    ts = toks_of(b)
    prev = None
    for k, t in ts:
        cur = ('c', t) if k == 'c' else ('s', t)
        if prev is not None:
            a, b2 = (prev, cur)
            if a[0] == 'c' and b2[0] == 'c':
                Ncc[a[1], b2[1]] += 1
            elif a[0] == 'c' and b2[0] == 's':
                R[a[1], vidx[b2[1]]] += 1
            elif a[0] == 's' and b2[0] == 'c':
                S[b2[1], vidx[a[1]]] += 1
        prev = cur
LPcc = np.full((K, K), FLOOR)
LPcv = np.full((K, V), FLOOR)
LPvc = np.full((V, K), FLOOR)
for (a, b), p in bi.items():
    ia = ci.get(a)
    ib = ci.get(b)
    va = vidx.get(a)
    vb = vidx.get(b)
    if ia is not None and ib is not None:
        LPcc[ia, ib] = p
    if ia is not None and vb is not None:
        LPcv[ia, vb] = p
    if va is not None and ib is not None:
        LPvc[va, ib] = p
tot = sum(uni.values())
LPuni = np.array([math.log(uni.get(c, 1) / tot) for c in cands])
LAM = 0.8
A = Ncc[np.ix_(top, top)].astype(float)
CONST = (R[top] @ LPvc + S[top] @ LPcv.T + LAM * LPuni).astype(float)
ANCHORS = {55: 'の', 15: 'い', 19: 'か', 51: 'な', 89: 'ん', 56: 'は', 48: 'で', 52: 'に', 49: 'と', 10: '、', 18: 'お', 23: 'さ', 29: 'く', 83: 'り', 40: 'た', 14: 'そ', 44: 'て', 47: 'し', 6: 'も', 27: 'っ', 34: 'す', 41: 'だ', 38: 'ど', 31: 'ま', 32: 'を', 13: '…', 85: '。'}

def total(M):
    Q = LPcc[M]
    return 2.0 * float(np.sum((A @ Q)[np.arange(N), M])) + float(np.sum(CONST[np.arange(N), M]))
anch = {i: ci[ANCHORS[c]] for i, c in enumerate(top) if c in ANCHORS and ANCHORS[c] in ci}
free = [i for i in range(N) if i not in anch]
used = set(anch.values())
uni_norm = np.array([uni.get(c, 1) / tot for c in cands])
best = None
bestsc = -1e+18
for trial in range(15):
    M = np.zeros(N, dtype=int)
    for i, x in anch.items():
        M[i] = x
    avail = [x for x in range(K) if x not in used]
    order = sorted(free, key=lambda i: -cnt[top[i]])
    if trial == 0:
        av = sorted(avail, key=lambda x: -uni_norm[x])
        for i, x in zip(order, av):
            M[i] = x
        rest = av[len(order):]
        for i in order[len(av):]:
            M[i] = rest.pop() if rest else 0
    else:
        random.shuffle(avail)
        for i, x in zip(order, avail):
            M[i] = x
    cursc = total(M)
    T0, T1 = (5.0, 0.02)
    ITERS = 80000
    for step in range(ITERS):
        T = T0 * (T1 / T0) ** (step / ITERS)
        i, j = random.sample(free, 2)
        M[i], M[j] = (M[j], M[i])
        ns = total(M)
        if ns > cursc or random.random() < math.exp((ns - cursc) / max(T, 1e-09)):
            cursc = ns
        else:
            M[i], M[j] = (M[j], M[i])
    for _ in range(60):
        imp = False
        Sm = 2.0 * (A @ LPcc[M]) + CONST
        for i in free:
            row = Sm[i]
            x0 = M[i]
            bx = int(np.argmax(row))
            if bx == x0:
                continue
            occ = [k2 for k2 in range(N) if M[k2] == bx]
            if len(occ) == 0:
                M[i] = bx
                ns = total(M)
                if ns > cursc + 1e-09:
                    cursc = ns
                    imp = True
                    Sm = 2.0 * (A @ LPcc[M]) + CONST
                continue
            j2 = occ[0]
            if j2 in anch:
                continue
            M[i], M[j2] = (M[j2], M[i])
            ns = total(M)
            if ns > cursc + 1e-09:
                cursc = ns
                imp = True
                Sm = 2.0 * (A @ LPcc[M]) + CONST
            else:
                M[i], M[j2] = (M[j2], M[i])
        if not imp:
            break
    sc = total(M)
    if sc > bestsc:
        bestsc = sc
        best = M.copy()
    print('  trial %d %.1f (best %.1f)' % (trial, sc, bestsc), flush=True)
M = best
mapping = {top[i]: cands[M[i]] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': bestsc}, open(_ptp_config.value('input_544961cac3'), 'wb'), -1)
print('BEST %.1f' % bestsc)
for c in sorted(mapping, key=lambda c: -cnt[c]):
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
