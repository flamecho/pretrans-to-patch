raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
msgs = json.load(open(_ptp_config.value('input_8f38617a17')))
lm = pickle.load(open(_ptp_config.value('input_70391ab4c6'), 'rb'))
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
ANCHOR = {sym2id['8124']: '…'}
SEED = {sym2id['812e']: '。'}

def build_init(shuffle_seed=None):
    M = np.zeros(NS + 1, dtype=np.int64)
    avail = [c for c in chars_freq]
    if shuffle_seed is not None:
        rng = random.Random(shuffle_seed)
        head = avail[:40]
        tail = avail[40:]
        rng.shuffle(tail)
        avail = head + tail
    used = set()
    for s, ch in ANCHOR.items():
        M[s] = chidx[ch]
        used.add(ch)
    for s, ch in SEED.items():
        if s not in ANCHOR:
            M[s] = chidx[ch]
            used.add(ch)
    i = 0
    for c in codes_freq:
        if c not in sym2id:
            continue
        sid = sym2id[c]
        if sid in ANCHOR or sid in SEED:
            continue
        while avail[i % len(avail)] in used:
            i += 1
            if i > len(avail) * 3:
                i = 0
        M[sid] = chidx[avail[i % len(avail)]]
        used.add(avail[i % len(avail)])
        i += 1
    M[BOUND] = V
    return M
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
ANCH_S = set(ANCHOR) | set(SEED)
cfw = np.array([max(cf.get(c, 1), 1) for c in codes_freq], dtype=np.float64)
swappable = np.array([sym2id[c] for c in codes_freq if sym2id[c] not in ANCH_S])
w = cfw[[codes_freq.index(c) for c in codes_freq if sym2id[c] not in ANCH_S]]
w = w / w.sum()

def run_sa(M, iters, T0, T1, label):
    cur = float((nn * LP[M[ii], M[jj]]).sum())
    best = cur
    bestM = M.copy()
    rng = np.random.default_rng(11)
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
            js, ns = ru
            mjs = np.where(js >= NS, V, M[js])
            mjs = np.where(js == v, mv, mjs)
            mjs = np.where(js == u, mu, mjs)
            d += float((ns * (LP[mv, mjs] - LP[mu, mjs])).sum())
        cu = CN.get(u)
        if cu is not None:
            iss, ns = cu
            mis = np.where(iss >= NS, V, M[iss])
            mis = np.where(iss == v, mv, mis)
            mis = np.where(iss == u, mu, mis)
            d += float((ns * (LP[mis, mv] - LP[mis, mu])).sum())
        rv = RN.get(v)
        if rv is not None:
            js, ns = rv
            mjs = np.where(js >= NS, V, M[js])
            mjs = np.where(js == u, mu, mjs)
            mjs = np.where(js == v, mv, mjs)
            d += float((ns * (LP[mu, mjs] - LP[mv, mjs])).sum())
        cv = CN.get(v)
        if cv is not None:
            iss, ns = cv
            mis = np.where(iss >= NS, V, M[iss])
            mis = np.where(iss == u, mu, mis)
            mis = np.where(iss == v, mv, mis)
            d += float((ns * (LP[mis, mu] - LP[mis, mv])).sum())
        if d > 0 or rng.random() < math.exp(d / max(T, 1e-09)):
            M[u], M[v] = (mv, mu)
            cur += d
            if cur > best:
                best = cur
                bestM = M.copy()
        if it % 400000 == 0:
            print(label, it, round(cur / nn.sum(), 4), round(best / nn.sum(), 4), flush=True)
    return (best, bestM)
M = build_init()
cur = float((nn * LP[M[ii], M[jj]]).sum())
print('init:', round(cur / nn.sum(), 4), flush=True)
best, bestM = run_sa(M, 4000000, 2.0, 0.05, 'SA1')
best, bestM = run_sa(bestM.copy(), 3000000, 0.5, 0.02, 'SA2')
np.save(_ptp_config.value('input_8f77700047'), bestM)
print('FINAL:', round(best / nn.sum(), 4))
