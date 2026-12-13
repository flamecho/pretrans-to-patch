raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
random.seed(1234)
np.random.seed(1234)
msgs = json.load(open(_ptp_config.value('input_df9492c95f')))
lm = pickle.load(open(_ptp_config.value('input_79dc2b7f11'), 'rb'))
uni = lm['uni']
FLOOR = lm['FLOOR']
chars = sorted([c for c in uni if c != '\n'])
chidx = {c: i for i, c in enumerate(chars)}
V = len(chars)
DIM = V + 1
sym2id = {}
tokens = []
for m in msgs:
    tokens.append(-2)
    for c in m:
        if c == '0a':
            tokens.append(-2)
        else:
            if c not in sym2id:
                sym2id[c] = len(sym2id)
            tokens.append(sym2id[c])
tokens.append(-2)
NS = len(sym2id)
BOUND = NS
cids = [sym2id[s] for s in sym2id]
cnt = collections.Counter()
for a, b in zip(tokens, tokens[1:]):
    x = BOUND if a == -2 else a
    y = BOUND if b == -2 else b
    cnt[x, y] += 1
print('symbols', NS, 'pairs', len(cnt))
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
    LP[j, DIM - 1] = FLOOR
LP[DIM - 1, DIM - 1] = 0.0
LP[:] = np.maximum(LP, FLOOR)
rowN = collections.defaultdict(list)
colN = collections.defaultdict(list)
for (x, y), n in cnt.items():
    rowN[x].append((y, n))
    colN[y].append((x, n))

def arr(d, skip=None):
    ks = []
    vs = []
    for k, n in d.items():
        ks.append(k if k is not None else NS)
        vs.append(n)
    return (np.array(ks, dtype=np.int32), np.array(vs, dtype=np.float64))
RN = {}
CN = {}
for i in range(NS + 1):
    if i in rowN:
        RN[i] = arr(rowN[i])
    if i in colN:
        CN[i] = arr(colN[i])
cf = collections.Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cf[c] += 1
codes_freq = [c for c, _ in cf.most_common()]
chars_freq = [c for c, _ in sorted(((c, n) for c, n in uni.items() if c != '\n'), key=lambda x: -x[1])]
M = np.zeros(NS + 1, dtype=np.int32)
for i, c in enumerate(codes_freq):
    M[sym2id[c]] = chidx[chars_freq[i % V]]
M[BOUND] = V

def full_score():
    return float(CNTM_sum if False else 0)
ii = []
jj = []
nn = []
for (x, y), n in cnt.items():
    ii.append(x)
    jj.append(y)
    nn.append(n)
ii = np.array(ii, dtype=np.int32)
jj = np.array(jj, dtype=np.int32)
nn = np.array(nn, dtype=np.float64)

def score():
    return float((nn * LP[M[ii], M[jj]]).sum())
cur = score()
print('init score:', cur / nn.sum(), 'per token')
rng = np.random.default_rng(7)
best = cur
bestM = M.copy()
T0, T1 = (2.0, 0.05)
ITERS = 1500000
syms = np.arange(NS)
deg = np.zeros(NS + 1)
for i in range(NS):
    deg[i] = len(rowN.get(i, [])) + len(colN.get(i, []))
for it in range(ITERS):
    T = T0 * (T1 / T0) ** (it / ITERS)
    u = int(rng.integers(0, NS))
    v = int(rng.integers(0, NS))
    if u == v:
        continue
    mu, mv = (M[u], M[v])
    d = 0.0
    ru = RN.get(u)
    rv = RN.get(v)
    cu = CN.get(u)
    cv = CN.get(v)
    if ru is not None:
        js, ns = ru
        mvv = np.where(js == BOUND, V, M[np.minimum(js, NS)])
        mjs = np.where(js >= NS, V, M[js])
        d += float((ns * (LP[mv, mjs] - LP[mu, mjs])).sum())
    if cu is not None:
        iss, ns = cu
        mis = np.where(iss >= NS, V, M[iss])
        d += float((ns * (LP[mis, mv] - LP[mis, mu])).sum())
    if rv is not None:
        js, ns = rv
        mjs = np.where(js >= NS, V, M[js])
        d += float((ns * (LP[mu, mjs] - LP[mv, mjs])).sum())
    if cv is not None:
        iss, ns = cv
        mis = np.where(iss >= NS, V, M[iss])
        d += float((ns * (LP[mis, mu] - LP[mis, mv])).sum())
    if d > 0 or rng.random() < math.exp(d / max(T, 1e-06)):
        M[u], M[v] = (mv, mu)
        cur += d
        if cur > best:
            best = cur
            bestM = M.copy()
    if it % 200000 == 0:
        print(it, round(cur / nn.sum(), 4), 'T=', round(T, 4), flush=True)
np.save(_ptp_config.value('input_757764420b'), bestM)
print('best score per token:', best / nn.sum())
