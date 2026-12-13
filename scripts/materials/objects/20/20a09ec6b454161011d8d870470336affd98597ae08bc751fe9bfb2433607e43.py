raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random, sys
import numpy as np
random.seed(11)
np.random.seed(11)
D = pickle.load(open(_ptp_config.value('input_33d9faf367'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = dict(D['uni'])
C = pickle.load(open(_ptp_config.value('input_e33ff976f3'), 'rb'))
Ncc = C['Ncc']
R = C['R']
S = C['S']
vocab = C['vocab']
cands = C['cands']
top = C['top']
cnt = C['cnt']
vidx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)
K = len(cands)
N = len(top)
ci = {c: i for i, c in enumerate(cands)}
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
LAM = 0.3
Ntt = Ncc[np.ix_(top, top)]
Rt = R[top]
St = S[top]
CONST = Rt @ LPvc + St @ LPcv.T + LAM * LPuni
ANCHORS = {55: 'の', 15: 'い', 19: 'か', 51: 'な', 89: 'ん', 56: 'は', 48: 'で', 52: 'に', 49: 'と', 10: '、', 18: 'お', 23: 'さ', 29: 'く', 83: 'り', 40: 'た', 14: 'そ'}

def score_matrix(M):
    G = LPcc[M]
    H = LPcc.T[M]
    return Ntt @ G + Ntt.T @ H + CONST

def total(M):
    Sm = score_matrix(M)
    return float(sum((Sm[i, M[i]] for i in range(N))))
ci_idx = {c: i for i, c in enumerate(top)}
free = [i for i, c in enumerate(top) if c not in ANCHORS]
anch = [(i, ci[ANCHORS[c]]) for i, c in enumerate(top) if c in ANCHORS]
best = None
bestsc = -1e+18
for restart in range(40):
    pool = [x for x in range(K) if x not in {a[1] for a in anch}]
    random.shuffle(pool)
    M = np.zeros(N, dtype=int)
    p = 0
    for i, x in anch:
        M[i] = x
    for i in free:
        M[i] = pool[p]
        p += 1
    cur = total(M)
    for it in range(80):
        improved = False
        Sm = score_matrix(M)
        idx = free[:]
        random.shuffle(idx)
        for a in idx:
            row = Sm[a]
            x0 = M[a]
            bx = int(np.argmax(row))
            if bx == x0:
                continue
            occ = np.where(M == bx)[0]
            if len(occ) == 0:
                M[a] = bx
                ns = total(M)
                if ns > cur + 1e-09:
                    cur = ns
                    improved = True
                    Sm = score_matrix(M)
                else:
                    M[a] = x0
            else:
                b = int(occ[0])
                if b in {a[0] for a in anch}:
                    continue
                M[a], M[b] = (M[b], M[a])
                ns = total(M)
                if ns > cur + 1e-09:
                    cur = ns
                    improved = True
                    Sm = score_matrix(M)
                else:
                    M[a], M[b] = (M[b], M[a])
        if not improved:
            break
    sc = total(M)
    if sc > bestsc:
        bestsc = sc
        best = M.copy()
    print('restart %d score %.1f (best %.1f)' % (restart, sc, bestsc), flush=True)
M = best
mapping = {top[i]: cands[M[i]] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': bestsc}, open(_ptp_config.value('input_772eac0247'), 'wb'), -1)
print('BEST %.1f' % bestsc)
for c in sorted(mapping, key=lambda c: -cnt[c]):
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
