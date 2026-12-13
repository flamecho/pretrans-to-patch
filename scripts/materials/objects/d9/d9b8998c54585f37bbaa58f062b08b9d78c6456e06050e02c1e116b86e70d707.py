raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
msgs = json.load(open(_ptp_config.value('input_78da0d92d8')))
lm = pickle.load(open(_ptp_config.value('input_2b486eed17'), 'rb'))
uni = lm['uni']
FLOOR = lm['FLOOR']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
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
        tokens.append(-2 if c == '0a' else sym2id[c])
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
M = np.load(_ptp_config.value('input_1b034b9ba5')).copy()
i8124 = sym2id['8124']
ell = chidx['…']
dol = chidx['＄']
cur_ell_holder = None
for s in sym2id:
    if M[sym2id[s]] == ell:
        cur_ell_holder = sym2id[s]
print('8124 idx', i8124, 'cur … holder', cur_ell_holder, '(8e13?', sym2id.get('8e13'), ')')
i8e13 = sym2id.get('8e13')
h_ell = cur_ell_holder
M[i8124] = ell
if i8e13 is not None:
    M[i8e13] = dol
    if h_ell is not None and h_ell != i8124 and (M[h_ell] == ell) and (h_ell != i8e13):
        M[h_ell] = dol if M[h_ell] == ell and i8e13 != h_ell else M[h_ell]
vals = [M[i8124]]
if i8e13 is not None:
    vals.append(M[i8e13])
if h_ell is not None and h_ell not in (i8124, i8e13):
    vals.append(M[h_ell])
cf = collections.Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cf[c] += 1
codes_freq = [c for c, _ in cf.most_common()]
ANCH = {i8124}
if i8e13 is not None:
    ANCH.add(i8e13)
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
nn_ = nn
swappable = np.array([sym2id[c] for c in codes_freq if sym2id[c] not in ANCH_S])
w = np.array([max(cf[c], 1) for c in codes_freq if sym2id[c] not in ANCH_S], dtype=np.float64)
w = w / w.sum()

def run_sa(M, iters, T0, T1, label):
    cur = float((nn_ * LP[M[ii], M[jj]]).sum())
    best = cur
    bestM = M.copy()
    rng = np.random.default_rng(31)
    for it in range(iters):
        T = T0 * (T1 / T0) ** (it / iters)
        u = int(swappable[rng.choice(len(swappable), p=w)])
        v = int(swappable[rng.choice(len(swappable), p=w)])
        if u == v:
            continue
        mu, mv = (M[u], M[v])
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
            print(label, it, round(cur / nn_.sum(), 4), round(best / nn_.sum(), 4), flush=True)
    return (best, bestM)
best, bestM = run_sa(M, 4000000, 0.4, 0.02, 'S6')
np.save(_ptp_config.value('input_71ab2ee8b8'), bestM)
print('FINAL6:', round(best / nn.sum(), 4))
