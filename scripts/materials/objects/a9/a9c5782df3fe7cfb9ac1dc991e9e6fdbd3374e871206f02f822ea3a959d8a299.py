"""用 lm2（更大语料）重跑替换密码 SA，假名固定为精确解。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, math, collections
import numpy as np
W = _ptp_config.value('input_56ad06eb7b')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
L = pickle.load(open(W + 'lm2.pkl', 'rb'))
uni = L['uni']
loguni = L['loguni']
FLOOR = L['FLOOR']
logbi = L['logbi']
chars = sorted(uni.keys())
chidx = {c: i for i, c in enumerate(chars)}
V = len(chars)
NW = V
dim = V + 1
print('V', V)
seq = []
for lead in range(129, 256):
    if 160 <= lead <= 223:
        continue
    if lead in (253, 254, 255):
        continue
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            ch = bytes([lead, trail]).decode('cp932')
            if len(ch) == 1:
                seq.append(ch)
        except Exception:
            pass

def idxc(code):
    v = int(code, 16)
    return ((v >> 8) - 129) * 256 + (v & 255)
KANA = {}
for m in msgs:
    for c in m:
        if c == '0a':
            continue
        j = idxc(c) + 80
        if 0 <= j < len(seq) and 12353 <= ord(seq[j]) <= 12438 and (c not in KANA):
            ch = seq[j]
            if ch in chidx:
                KANA[c] = chidx[ch]
print('kana', len(KANA))
sym2id = {}
tokens = []
for m in msgs:
    tokens.append(-1)
    for c in m:
        if c == '0a':
            tokens.append(-1)
        else:
            if c not in sym2id:
                sym2id[c] = len(sym2id)
            tokens.append(sym2id[c])
tokens.append(-1)
NS = len(sym2id)
print('symbols', NS)
LP = np.full((dim, dim), FLOOR, dtype=np.float32)
for (a, b), v in logbi.items():
    if a == '\n' or b == '\n':
        continue
    LP[chidx[a], chidx[b]] = v
for j, c in enumerate(chars):
    LP[:, j] = np.maximum(LP[:, j], loguni[c] - 3.0)
    LP[j, :] = np.maximum(LP[j, :], loguni[c] - 3.0)
for j, c in enumerate(chars):
    LP[V, j] = loguni[c]
LP[:, V] = FLOOR
LP[V, V] = 0.0
bestM = np.load(W + 'bestM7.npy')
uni_old = pickle.load(open(W + 'lm.pkl', 'rb'))['uni']
chars_old = sorted([c for c in uni_old if c != '\n']) + ['＄']
M = np.full(NS, -1, dtype=np.int64)
used = set()
for c, sid in sym2id.items():
    if c in KANA:
        M[sid] = KANA[c]
        used.add(KANA[c])
for c, sid in sym2id.items():
    if M[sid] >= 0:
        continue
    oi = bestM[sid]
    och = chars_old[oi] if 0 <= oi < len(chars_old) else None
    if och in chidx and chidx[och] not in used:
        M[sid] = chidx[och]
        used.add(chidx[och])
free = [i for i in range(V) if i not in used]
fi = 0
for sid in range(NS):
    if M[sid] < 0:
        M[sid] = free[fi]
        fi += 1
print('filled', fi)
cf = collections.Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cf[c] += 1
cnt = collections.Counter()
a = tokens[0]
for t in tokens[1:]:
    cnt[a, t] += 1
    a = t
rowN = collections.defaultdict(list)
colN = collections.defaultdict(list)
for (x, y), n in cnt.items():
    rowN[x].append((y, n))
    colN[y].append((x, n))
RN = {}
CN = {}
for i in range(NS):
    if i in rowN:
        RN[i] = (np.array([k for k, _ in rowN[i]], dtype=np.int64), np.array([v for _, v in rowN[i]], dtype=np.float64))
    if i in colN:
        CN[i] = (np.array([k for k, _ in colN[i]], dtype=np.int64), np.array([v for _, v in colN[i]], dtype=np.float64))
Mp = np.concatenate([M, np.arange(NS, dim, dtype=np.int64)])

def rowmats(ks):
    """map sym ids -> char indices, with boundary -> V"""
    return np.where(ks >= NS, V, Mp[ks])
nn_ = np.zeros((dim, dim), dtype=np.float64)
for (x, y), n in cnt.items():
    nn_[V if x < 0 else x, V if y < 0 else y] += n
tot_n = nn_.sum()
xx, yy = np.nonzero(nn_)

def total(Mcur):
    Mp2 = np.concatenate([Mcur, np.arange(NS, dim, dtype=np.int64)])
    return float((nn_[xx, yy] * LP[np.where(xx >= NS, xx, Mp2[xx]), np.where(yy >= NS, yy, Mp2[yy])]).sum())
BK = set()
for c in KANA:
    BK.add(sym2id[c])
for extra in ('8124', '8e13'):
    if extra in sym2id:
        BK.add(sym2id[extra])
order = [sym2id[c] for c, _ in cf.most_common() if sym2id[c] not in BK]
swappable = np.array(order, dtype=np.int64)
w = np.array([max(cf[c], 1) for c, _ in cf.most_common() if sym2id[c] not in BK], dtype=np.float64)
w /= w.sum()
print('swappable', len(swappable))
Mcur = M.copy()
cur = total(Mcur)
best = cur
bestMarr = Mcur.copy()
rng = np.random.default_rng(7)
ITERS = 6000000
for it in range(ITERS):
    T = 0.5 * (0.02 / 0.5) ** (it / ITERS)
    u = int(swappable[rng.choice(len(swappable), p=w)])
    v = int(swappable[rng.choice(len(swappable), p=w)])
    if u == v:
        continue
    mu, mv = (Mcur[u], Mcur[v])
    d = 0.0
    for arr, which in ((RN.get(u), 0), (CN.get(u), 1)):
        if arr is None:
            continue
        ks, ns_ = arr
        mks = np.where(ks >= NS, V, Mcur[np.minimum(ks, NS - 1)])
        mks = np.where(ks == v, mv, mks)
        if which == 0:
            d += float((ns_ * (LP[mv, mks] - LP[mu, mks])).sum())
        else:
            d += float((ns_ * (LP[mks, mv] - LP[mks, mu])).sum())
    for arr, which in ((RN.get(v), 0), (CN.get(v), 1)):
        if arr is None:
            continue
        ks, ns_ = arr
        mks = np.where(ks >= NS, V, Mcur[np.minimum(ks, NS - 1)])
        mks = np.where(ks == u, mu, mks)
        if which == 0:
            d += float((ns_ * (LP[mu, mks] - LP[mv, mks])).sum())
        else:
            d += float((ns_ * (LP[mks, mu] - LP[mks, mv])).sum())
    if d > 0 or rng.random() < math.exp(d / max(T, 1e-09)):
        Mcur[u], Mcur[v] = (mv, mu)
        cur += d
        if cur > best:
            best = cur
            bestMarr = Mcur.copy()
    if it % 1000000 == 0:
        print('it', it, round(cur / tot_n, 4), round(best / tot_n, 4), flush=True)
np.save(W + 'bestM_lm2.npy', bestMarr)
print('FINAL', round(best / tot_n, 4))
