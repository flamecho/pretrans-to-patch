raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
msgs = json.load(open(_ptp_config.value('input_87b284b274')))
lm = pickle.load(open(_ptp_config.value('input_3c3dffe21e'), 'rb'))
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
cnt = collections.Counter()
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
chars_freq = [c for c, _ in sorted(((c, n) for c, n in uni.items() if c != '\n'), key=lambda x: -x[1])]
M = np.zeros(NS + 1, dtype=np.int64)
for i, c in enumerate(codes_freq):
    M[sym2id[c]] = chidx[chars_freq[i % V]]
M[BOUND] = V

def score():
    return float((nn * LP[M[ii], M[jj]]).sum())
cur = score()
print('init per-token:', round(cur / nn.sum(), 4), flush=True)
rng = np.random.default_rng(7)
best = cur
bestM = M.copy()
T0, T1 = (3.0, 0.03)
ITERS = int(sys.argv[1]) if len(sys.argv) > 1 else 2000000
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
            if y == BOUND:
                ks.append(BOUND)
                vs.append(n)
            elif y != i:
                ks.append(y)
                vs.append(n)
        RN[i] = (np.array(ks, dtype=np.int64), np.array(vs, dtype=np.float64))
    if i in colN:
        ks = []
        vs = []
        for x, n in colN[i]:
            if x == BOUND:
                ks.append(BOUND)
                vs.append(n)
            elif x != i:
                ks.append(x)
                vs.append(n)
        CN[i] = (np.array(ks, dtype=np.int64), np.array(vs, dtype=np.float64))
n_uv = cnt.get((u, v), 0) if False else 0
for it in range(ITERS):
    T = T0 * (T1 / T0) ** (it / ITERS)
    u = int(rng.integers(0, NS))
    v = int(rng.integers(0, NS))
    if u == v:
        continue
    mu, mv = (M[u], M[v])
    d = 0.0
    ru = RN.get(u)
    if ru is not None:
        js, ns = ru
        mjs = np.where(js >= NS, V, M[js])
        d += float((ns * (LP[mv, mjs] - LP[mu, mjs])).sum())
    cu = CN.get(u)
    if cu is not None:
        iss, ns = cu
        mis = np.where(iss >= NS, V, M[iss])
        d += float((ns * (LP[mis, mv] - LP[mis, mu])).sum())
    rv = RN.get(v)
    if rv is not None:
        js, ns = rv
        mjs = np.where(js >= NS, V, M[js])
        d += float((ns * (LP[mu, mjs] - LP[mv, mjs])).sum())
    cv = CN.get(v)
    if cv is not None:
        iss, ns = cv
        mis = np.where(iss >= NS, V, M[iss])
        d += float((ns * (LP[mis, mu] - LP[mis, mv])).sum())
    n1 = cnt.get((u, v), 0)
    if n1:
        d += n1 * (LP[mv, mu] - LP[mu, mv])
    n2 = cnt.get((v, u), 0)
    if n2:
        d += n2 * (LP[mu, mv] - LP[mv, mu])
    if d > 0 or rng.random() < math.exp(d / max(T, 1e-09)):
        M[u], M[v] = (mv, mu)
        cur += d
        if cur > best:
            best = cur
            bestM = M.copy()
    if it % 250000 == 0:
        print(it, round(cur / nn.sum(), 4), 'T=', round(T, 3), flush=True)
np.save(_ptp_config.value('input_0b324156a0'), bestM)
np.save(_ptp_config.value('input_d03adda0bd'), np.array([sym2id[s] for s in sorted(sym2id)]))
import json as J
J.dump({s: i for i, s in enumerate(sorted(sym2id.keys()))}, open(_ptp_config.value('input_57944ded5c'), 'w'))
print('done. best per-token:', round(best / nn.sum(), 4))
