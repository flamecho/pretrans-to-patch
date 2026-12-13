"""Many-to-one solver: each code independently picks the best character.
   (Haruka1 Ultimate uses glyph-index codes: one character may have several codes.)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random
import numpy as np
random.seed(1)
np.random.seed(1)
D = pickle.load(open(_ptp_config.value('input_ed0150c615'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = D['uni']
blocks = pickle.load(open(_ptp_config.value('input_b25ea5d764'), 'rb'))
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
import collections
cnt = collections.Counter()
for b in blocks:
    for k, t in toks_of(b):
        if k == 'c':
            cnt[t] += 1
TH = 300
top = [c for c in range(256) if cnt[c] >= TH]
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
LAM = 1.0
A = Ncc[np.ix_(top, top)].astype(float)
CONST = (R[top] @ LPvc + S[top] @ LPcv.T + LAM * LPuni).astype(float)
ANCHORS = {55: 'の', 75: 'の', 15: 'い', 19: 'か', 51: 'な', 89: 'ん', 56: 'は', 48: 'で', 52: 'に', 49: 'と', 10: '、', 18: 'お', 23: 'さ', 29: 'く', 83: 'り', 40: 'た', 14: 'そ', 44: 'て', 47: 'し', 6: 'も', 27: 'つ'}

def total(M):
    Q = LPcc[M]
    return 2.0 * float(np.sum((A @ Q)[np.arange(N), M])) + float(np.sum(CONST[np.arange(N), M]))
uni_norm = np.array([uni.get(c, 1) / tot for c in cands])
M = np.zeros(N, dtype=int)
for i, c in enumerate(top):
    f = cnt[c] / max(1, sum(cnt.values()))
    M[i] = int(np.argmin(np.abs(uni_norm - f)))
for i, c in enumerate(top):
    if c in ANCHORS and ANCHORS[c] in ci:
        M[i] = ci[ANCHORS[c]]
print('init %.1f' % total(M), flush=True)
bestsc = -1e+18
bestmap = None
for trial in range(8):
    Mx = M.copy()
    if trial > 0:
        idx = [i for i, c in enumerate(top) if c not in ANCHORS]
        for i in random.sample(idx, min(len(idx) // 3, 40)):
            Mx[i] = random.randrange(K)
    cursc = total(Mx)
    for it in range(120):
        Sm = 2.0 * (A @ LPcc[Mx]) + CONST
        newM = np.array([ci[ANCHORS[top[i]]] if top[i] in ANCHORS else int(np.argmax(Sm[i])) for i in range(N)])
        ns = total(newM)
        if ns <= cursc + 1e-06:
            Mx = newM
            cursc = ns
            break
        Mx = newM
        cursc = ns
    if cursc > bestsc:
        bestsc = cursc
        bestmap = Mx.copy()
    print('  trial %d score %.1f (best %.1f)' % (trial, cursc, bestsc), flush=True)
M = bestmap
mapping = {top[i]: cands[M[i]] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': bestsc}, open(_ptp_config.value('input_1fa8c134ca'), 'wb'), -1)
print('BEST %.1f' % bestsc)
for c in sorted(mapping, key=lambda c: -cnt[c]):
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
