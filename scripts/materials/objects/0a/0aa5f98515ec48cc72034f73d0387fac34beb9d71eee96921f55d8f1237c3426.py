"""Fast solver: total = 2*sum_a (A@Q)[a][M[a]] + sum_a CONST[a][M[a]]
   where A=Ntt (code-code bigram counts), Q = LPcc[M] (N,K).
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random
import numpy as np
random.seed(5)
np.random.seed(5)
D = pickle.load(open(_ptp_config.value('input_4c4093a2b4'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = D['uni']
C = pickle.load(open(_ptp_config.value('input_e57d4ca061'), 'rb'))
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
LAM = 1.0
A = Ncc[np.ix_(top, top)].astype(np.float64)
CONST = (R[top] @ LPvc + S[top] @ LPcv.T + LAM * LPuni).astype(np.float64)
ANCHORS = {55: 'の', 15: 'い', 19: 'か', 51: 'な', 89: 'ん', 56: 'は', 48: 'で', 52: 'に', 49: 'と', 10: '、', 18: 'お', 23: 'さ', 29: 'く', 83: 'り', 40: 'た', 14: 'そ'}

def total(M):
    Q = LPcc[M]
    return 2.0 * float(np.sum((A @ Q)[np.arange(N), M])) + float(np.sum(CONST[np.arange(N), M]))
anch = {i: ci[ANCHORS[c]] for i, c in enumerate(top) if c in ANCHORS}
free = [i for i in range(N) if i not in anch]
used = set(anch.values())
order = sorted(free, key=lambda i: -cnt[top[i]])
pool = sorted([x for x in range(K) if x not in used], key=lambda x: -uni.get(cands[x], 0))
M = np.zeros(N, dtype=int)
for i, x in anch.items():
    M[i] = x
for i, x in zip(order, pool):
    M[i] = x
print('init %.1f' % total(M), flush=True)
best = M.copy()
bestsc = total(M)
cur = M.copy()
cursc = bestsc
T0, T1 = (6.0, 0.03)
ITERS = 120000
for step in range(ITERS):
    T = T0 * (T1 / T0) ** (step / ITERS)
    i, j = random.sample(free, 2)
    cur[i], cur[j] = (cur[j], cur[i])
    ns = total(cur)
    if ns > cursc or random.random() < math.exp((ns - cursc) / max(T, 1e-09)):
        cursc = ns
        if ns > bestsc:
            bestsc = ns
            best = cur.copy()
    else:
        cur[i], cur[j] = (cur[j], cur[i])
    if step % 20000 == 0:
        print('  step %d T=%.3f cur=%.1f best=%.1f' % (step, T, cursc, bestsc), flush=True)
M = best.copy()
cursc = bestsc
for _ in range(40):
    imp = False
    Q = LPcc[M]
    Sm = 2.0 * (A @ Q) + CONST
    for i in free:
        row = Sm[i]
        x0 = M[i]
        bx = int(np.argmax(row))
        if bx == x0:
            continue
        occ = [k for k in range(N) if M[k] == bx]
        j = occ[0]
        if j in anch:
            continue
        M[i], M[j] = (M[j], M[i])
        ns = total(M)
        if ns > cursc + 1e-09:
            cursc = ns
            imp = True
            Q = LPcc[M]
            Sm = 2.0 * (A @ Q) + CONST
        else:
            M[i], M[j] = (M[j], M[i])
    if not imp:
        break
bestsc = cursc
best = M.copy()
mapping = {top[i]: cands[best[i]] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': bestsc}, open(_ptp_config.value('input_87f8f25506'), 'wb'), -1)
print('BEST %.1f' % bestsc)
for c in sorted(mapping, key=lambda c: -cnt[c]):
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
