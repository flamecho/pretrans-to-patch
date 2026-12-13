raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections, random, math, sys
import numpy as np
random.seed(7)
np.random.seed(7)
D = pickle.load(open(_ptp_config.value('input_2ff595bf04'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = dict(D['uni'])
C = pickle.load(open(_ptp_config.value('input_0a0c5df139'), 'rb'))
Ncc = C['Ncc']
Rck = C['Rck']
Skc = C['Skc']
vocab = C['vocab']
cands = C['cands']
top = C['top']
cnt = C['cnt']
vidx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)
K = len(cands)
N = len(top)
print('V', V, 'K', K, 'N', N)
LPcc = np.full((K, K), FLOOR)
LPcv = np.full((K, V), FLOOR)
LPvc = np.full((V, K), FLOOR)
ci = {c: i for i, c in enumerate(cands)}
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
LAM = 0.5
Ntt = Ncc[np.ix_(top, top)]
Rt = Rck[top]
St = Skc[top]
CONST = Rt @ LPvc + St @ LPcv.T + LAM * LPuni
CONST = Rt @ LPvc + St @ LPcv.T + LAM * LPuni
print('CONST', CONST.shape)

def score_matrix(M):
    G = LPcc[M]
    H = LPcc.T[M]
    H = LPcc.T[M]
    T1 = Ntt @ G
    T2 = Ntt.T @ H
    return T1 + T2 + CONST

def total(M):
    S = score_matrix(M)
    return sum((S[i, M[i]] for i in range(N)))
best = None
bestsc = -1e+18
for restart in range(6):
    order = list(range(K))
    random.shuffle(order)
    M = np.array(order[:N])
    cur = total(M)
    for it in range(60):
        improved = False
        S = score_matrix(M)
        idx = list(range(N))
        random.shuffle(idx)
        for a in idx:
            row = S[a]
            x0 = M[a]
            bestx = int(np.argmax(row))
            if bestx == x0:
                continue
            occ = np.where(M == bestx)[0]
            if len(occ) == 0:
                delta = row[bestx] - row[x0]
                M[a] = bestx
                newsc = total(M)
                if newsc < cur:
                    M[a] = x0
                else:
                    cur = newsc
                    improved = True
                    S = score_matrix(M)
            else:
                b = occ[0]
                if b == a:
                    continue
                old = (M[a], M[b])
                M[a], M[b] = (M[b], M[a])
                newsc = total(M)
                if newsc > cur + 1e-09:
                    cur = newsc
                    improved = True
                    S = score_matrix(M)
                else:
                    M[a], M[b] = old
        if not improved:
            break
    sc = total(M)
    print('restart', restart, 'score %.1f' % sc, flush=True)
    if sc > bestsc:
        bestsc = sc
        best = M.copy()
M = best
mapping = {top[i]: cands[M[i]] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': bestsc}, open(_ptp_config.value('input_5e6f49aacf'), 'wb'), -1)
print('best score %.1f' % bestsc)
order = sorted(mapping, key=lambda c: -cnt[c])
print('--- solved map (by frequency)')
for c in order:
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
