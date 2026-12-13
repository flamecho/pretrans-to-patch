raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
msgs = json.load(open(_ptp_config.value('input_2e79c5413e')))
lm = pickle.load(open(_ptp_config.value('input_cb96a4012a'), 'rb'))
uni = lm['uni']
FLOOR = lm['FLOOR']
chars = sorted([c for c in uni if c != '\n'])
chars.append('＄')
uni['＄'] = 25000
chidx = {c: i for i, c in enumerate(chars)}
V = len(chars)
DIM = V + 1
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
NS = len(sym2id)
BOUND = NS
cnt = collections.Counter()
tokens = []
for m in msgs:
    tokens.append(-2)
    for c in m:
        if c == '0a':
            tokens.append(-2)
        else:
            tokens.append(sym2id[c])
tokens.append(-2)
for a, b in zip(tokens, tokens[1:]):
    x = BOUND if a == -2 else a
    y = BOUND if b == -2 else b
    cnt[x, y] += 1
LP = np.full((DIM, DIM), FLOOR, dtype=np.float64)
for (a, b), v in lm['logbi_keys']:
    if a == '\n' or b == '\n':
        continue
    LP[chidx[a], chidx[b]] = v
tot = sum(uni.values())
for j, c in enumerate(chars):
    u = math.log((uni[c] + 0.5) / (tot + 0.5 * V))
    LP[:, j] = np.maximum(LP[:, j], u - 4.0)
    LP[j, :] = np.maximum(LP[j, :], u - 4.0)
for j, c in enumerate(chars):
    LP[DIM - 1, j] = math.log((uni[c] + 0.5) / (tot + 0.5 * V))
LP[:, DIM - 1] = FLOOR
LP[DIM - 1, DIM - 1] = 0.0
LP[:] = np.maximum(LP, FLOOR)
p = chidx['＄']
LP[p, p] = 0.5
for j, c in enumerate(chars):
    u = math.log((uni[c] + 0.5) / (tot + 25000 + 0.5 * V))
    LP[p, j] = max(LP[p, j], u - 4.0)
    LP[j, p] = max(LP[j, p], u - 4.0)
LP[p, DIM - 1] = FLOOR
LP[DIM - 1, p] = FLOOR
LP[:] = np.maximum(LP, FLOOR)
LP[p, p] = 0.5
ii = []
jj = []
nn = []
for (x, y), n in cnt.items():
    ii.append(x)
    jj.append(y)
    nn.append(n)
ii = np.array(ii, dtype=np.int64)
jj = np.array(jj, dtype=np.int64)
nn = np.array(nn, dtype=np.float64)
cf = collections.Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cf[c] += 1
codes_freq = [c for c, _ in cf.most_common()]
ANCH = {sym2id['8124']: '＄'}
ANCH_S = set(ANCH)
rowN = collections.defaultdict(list)
colN = collections.defaultdict(list)
for (x, y), n in cnt.items():
    rowN[x].append((y, n))
    colN[y].append((x, n))
RN = {}
CN = {}
for i in range(NS):
    if i in rowN:
        ks = []
        vs = []
        for y, n in rowN[i]:
            ks.append(y)
            vs.append(n)
        RN[i] = (np.array(ks, dtype=np.int64), np.array(vs, dtype=np.float64))
    if i in colN:
        ks = []
        vs = []
        for x, n in colN[i]:
            ks.append(x)
            vs.append(n)
        CN[i] = (np.array(ks, dtype=np.int64), np.array(vs, dtype=np.float64))
ii = np.array(ii, dtype=np.int64)
jj = np.array(jj, dtype=np.int64)
nn = np.array(nn, dtype=np.float64)
M = np.load(_ptp_config.value('input_1210a36eaa')).copy()
old_dollar_holder = None
for s in sym2id:
    if M[sym2id[s]] == chidx['＄']:
        old_dollar_holder = sym2id[s]
M[sym2id['8124']] = chidx['＄']
if old_dollar_holder is not None and old_dollar_holder != sym2id['8124']:
    M[old_dollar_holder] = chidx['…']
swappable = np.array([sym2id[c] for c in codes_freq if sym2id[c] not in ANCH])
w = np.array([max(cf[c], 1) for c in codes_freq if sym2id[c] not in ANCH], dtype=np.float64)
w = w / w.sum()

def run_sa(M, iters, T0, T1, label):
    cur = float((nn * LP[M[ii], M[jj]]).sum())
    best = cur
    bestM = M.copy()
    rng = np.random.default_rng(23)
    for it in range(iters):
        T = T0 * (T1 / T0) ** (it / iters)
        u = int(swappable[rng.choice(len(swappable), p=w)])
        v = int(swappable[rng.choice(len(swappable), p=w)])
        if u == v:
            continue
        mu, mv = (M[u], M[v])
        d = 0.0
        for NBm, swap_with in ((RN.get(u), v), (CN.get(u), v), (RN.get(v), u), (CN.get(v), u)):
            if NBm is None:
                continue
            ks, ns = NBm
            mks = np.where(ks >= NS, V, M[ks])
            mks = np.where(ks == swap_with, mu if NBm is RN.get(v) or NBm is CN.get(u) else mv, mks)
        d = 0.0
        ru = RN.get(u)
        if ru is not None:
            ks, ns = ru
            mks = np.where(ks >= NS, V, M[ks])
            mks = np.where(ks == v, mv, mks)
            d += float((ns * (LP[mv, mks] - LP[mu, mks])).sum())
        cu = CN.get(u)
        if cu is not None:
            ks, ns = cu
            mks = np.where(ks >= NS, V, M[ks])
            mks = np.where(ks == v, mv, mks)
            d += float((ns * (LP[mks, mv] - LP[mks, mu])).sum())
        rv = RN.get(v)
        if rv is not None:
            ks, ns = rv
            mks = np.where(ks >= NS, V, M[ks])
            mks = np.where(ks == u, mu, mks)
            d += float((ns * (LP[mu, mks] - LP[mv, mks])).sum())
        cv = CN.get(v)
        if cv is not None:
            ks, ns = cv
            mks = np.where(ks >= NS, V, M[ks])
            mks = np.where(ks == u, mu, mks)
            d += float((ns * (LP[mks, mu] - LP[mks, mv])).sum())
        if d > 0 or rng.random() < math.exp(d / max(T, 1e-09)):
            M[u], M[v] = (mv, mu)
            cur += d
            if cur > best:
                best = cur
                bestM = M.copy()
        if it % 500000 == 0:
            print(label, it, round(cur / nn.sum(), 4), round(best / nn.sum(), 4), flush=True)
    return (best, bestM)
best, bestM = run_sa(M, 6000000, 0.8, 0.03, 'S5')
np.save(_ptp_config.value('input_ed2f835671'), bestM)
print('FINAL5:', round(best / nn.sum(), 4))
