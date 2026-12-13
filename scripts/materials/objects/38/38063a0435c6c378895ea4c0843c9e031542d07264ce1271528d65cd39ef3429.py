"""Slot-based solver: each character has CAP slots, so a character may own up to
   CAP different glyph-index codes (single-shot injection on slots)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random
import numpy as np
random.seed(21)
np.random.seed(21)
D = pickle.load(open(_ptp_config.value('input_ea918ac653'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = D['uni']
blocks = pickle.load(open(_ptp_config.value('input_d51cc84638'), 'rb'))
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
CAP = 2
NS = K * CAP
ANCHORS = {55: 'の', 75: 'の', 15: 'い', 19: 'か', 51: 'な', 89: 'ん', 56: 'は', 48: 'で', 52: 'に', 49: 'と', 10: '、', 18: 'お', 23: 'さ', 29: 'く', 83: 'り', 40: 'た', 14: 'そ', 44: 'て', 47: 'し', 6: 'も', 27: 'つ', 85: '。', 36: '？'}

def chof(slot):
    return slot % K

def total(M):
    Q = LPcc[chof(M)]
    return 2.0 * float(np.sum((A @ Q)[np.arange(N), chof(M)])) + float(np.sum(CONST[np.arange(N), chof(M)]))
anch = {}
for i, c in enumerate(top):
    if c in ANCHORS and ANCHORS[c] in ci:
        anch[i] = ci[ANCHORS[c]]
free = [i for i in range(N) if i not in anch]
uni_norm = np.array([uni.get(c, 1) / tot for c in cands])
best = None
bestsc = -1e+18
for trial in range(12):
    used = set(anch.values())
    M = np.zeros(N, dtype=int)
    for i, x in anch.items():
        M[i] = x
    order = sorted(free, key=lambda i: -cnt[top[i]])
    slots = []
    for x in sorted(range(K), key=lambda x: -uni_norm[x]):
        for c in range(CAP):
            slots.append(x + c * K)
    slots = [s for s in slots if s not in used]
    for i, s in zip(order, slots):
        M[i] = s
    rest = [s for s in range(NS) if s not in used and s not in slots]
    k = 0
    for i in free:
        if M[i] == 0:
            if k < len(rest):
                M[i] = rest[k]
                k += 1
    if trial > 0:
        for i in random.sample(free, min(len(free), 50)):
            M[i] = random.randrange(NS)
    cursc = total(M)
    T0, T1 = (4.0, 0.02)
    ITERS = 60000
    for step in range(ITERS):
        T = T0 * (T1 / T0) ** (step / ITERS)
        i, j = random.sample(free, 2)
        M[i], M[j] = (M[j], M[i])
        ns = total(M)
        if ns > cursc or random.random() < math.exp((ns - cursc) / max(T, 1e-09)):
            cursc = ns
        else:
            M[i], M[j] = (M[j], M[i])
    for _ in range(40):
        imp = False
        Sm = 2.0 * (A @ LPcc[chof(M)]) + CONST
        for i in free:
            row = Sm[i]
            cur = chof(M[i])
            bx = int(np.argmax(row))
            if bx == cur:
                continue
            occ = [k2 for k2 in range(N) if chof(M[k2]) == bx]
            if len(occ) < CAP:
                M[i] = bx
                imp = True
            else:
                j2 = occ[0]
                if j2 in anch:
                    continue
                M[i], M[j2] = (M[j2], M[i])
                ns = total(M)
                if ns > cursc + 1e-09:
                    cursc = ns
                    imp = True
                else:
                    M[i], M[j2] = (M[j2], M[i])
            cursc = total(M)
        if not imp:
            break
    sc = total(M)
    if sc > bestsc:
        bestsc = sc
        best = M.copy()
    print('  trial %d score %.1f (best %.1f)' % (trial, sc, bestsc), flush=True)
M = best
mapping = {top[i]: cands[chof(M[i])] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': bestsc}, open(_ptp_config.value('input_f174fc5bfb'), 'wb'), -1)
print('BEST %.1f' % bestsc)
for c in sorted(mapping, key=lambda c: -cnt[c]):
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
