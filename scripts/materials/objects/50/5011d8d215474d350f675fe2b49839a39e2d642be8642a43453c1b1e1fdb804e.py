"""快速求解器：向量化坐标上升 + lm2(6 部作品) bigram，假名固定。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, collections, random, time
import numpy as np
W = _ptp_config.value('input_91aa1d3275')
msgs = json.load(open(W + 'full_msgs_v4.json', encoding='utf-8'))
L = pickle.load(open(W + 'lm2.pkl', 'rb'))
uni = L['uni']
loguni = L['loguni']
FLOOR = L['FLOOR']
logbi = L['logbi']
chars = sorted(uni.keys())
chidx = {c: i for i, c in enumerate(chars)}
V = len(chars)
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
KANA = {}
for c, sid in sym2id.items():
    j = idxc(c) + 80
    if 0 <= j < len(seq) and 12353 <= ord(seq[j]) <= 12438:
        ch = seq[j]
        if ch in chidx:
            KANA[sid] = chidx[ch]
print('kana', len(KANA))
LP = np.full((dim, dim), FLOOR, dtype=np.float32)
for (a, b), v in logbi.items():
    if a == '\n' or b == '\n':
        continue
    LP[chidx[a], chidx[b]] = v
for j, c in enumerate(chars):
    LP[:, j] = np.maximum(LP[:, j], loguni[c] - 3.0)
    LP[j, :] = np.maximum(LP[j, :], loguni[c] - 3.0)
LP[:, V] = FLOOR
LP[V, :] = FLOOR
for j, c in enumerate(chars):
    LP[V, j] = loguni[c]
LP[V, V] = 0.0
BND = NS
pre = collections.defaultdict(collections.Counter)
post = collections.defaultdict(collections.Counter)
tk = [BND if t < 0 else t for t in tokens]
for i in range(len(tk) - 1):
    a, b = (tk[i], tk[i + 1])
    post[a][b] += 1
    pre[b][a] += 1
print('context built')

def arrays(d, u):
    c = d.get(u)
    if not c:
        return None
    ks = np.fromiter(c.keys(), dtype=np.int64, count=len(c))
    vs = np.fromiter(c.values(), dtype=np.float64, count=len(c))
    return (ks, vs)
PRE = {u: arrays(pre, u) for u in range(NS + 1)}
POST = {u: arrays(post, u) for u in range(NS + 1)}
M = np.full(NS, -1, dtype=np.int64)
used = np.zeros(V, dtype=np.int64)
for sid, c in KANA.items():
    M[sid] = c
    used[c] += 1
b7 = np.load(W + 'bestM7.npy')
L0 = pickle.load(open(W + 'lm.pkl', 'rb'))
chars0 = sorted([c for c in L0['uni'] if c != '\n']) + ['＄']
free = [i for i in range(V)]
random.seed(1)
for sid in range(NS):
    if M[sid] >= 0:
        continue
    oi = b7[sid] if sid < len(b7) else 0
    ch = chars0[oi] if oi < len(chars0) else None
    if ch in chidx and used[chidx[ch]] == 0:
        M[sid] = chidx[ch]
        used[M[sid]] += 1
for sid in range(NS):
    if M[sid] < 0:
        for f in free:
            if used[f] == 0:
                M[sid] = f
                used[f] += 1
                break
print('init done')

def total_score(Mcur=None):
    Mu = M if Mcur is None else Mcur
    Mx = np.concatenate([Mu, [V]])
    return float(LP[Mx[tk[:-1]], Mx[tk[1:]]].sum())
Mx = np.concatenate([M, [V]])

def sweep(order):
    improved = 0
    for u in order:
        cur = M[u]
        S = np.zeros(V, dtype=np.float32)
        pp = PRE.get(u)
        if pp is not None:
            ks, vs = pp
            S += vs @ LP[Mx[ks], :V]
        qq = POST.get(u)
        if qq is not None:
            ks, vs = qq
            S += LP[:V, Mx[ks]].dot(vs)
        S2 = S.copy()
        S2[used > 0] = -1000000000.0
        S2[cur] = S[cur]
        best = int(np.argmax(S2))
        if S2[best] > S[cur] + 1e-06:
            used[cur] -= 1
            used[best] += 1
            M[u] = best
            Mx[u] = best
            improved += 1
    return improved
t0 = time.time()
bestM = M.copy()
bestS = total_score()
for rnd in range(12):
    order = list(range(NS))
    random.shuffle(order)
    for it in range(8):
        imp = sweep(order)
        if imp == 0:
            break
    cur = total_score()
    if cur > bestS:
        bestS = cur
        bestM = M.copy()
    print('round', rnd, 'improved', imp, 'score %.4f' % (cur / sum((len(m) for m in msgs))), 'best %.4f' % (bestS / sum((len(m) for m in msgs))), '%.0fs' % (time.time() - t0), flush=True)
    for _ in range(5):
        a = random.randrange(NS)
        b = random.randrange(NS)
        if M[a] == M[b]:
            continue
        used[M[a]] -= 1
        used[M[b]] -= 1
        M[a], M[b] = (M[b], M[a])
        used[M[a]] += 1
        used[M[b]] += 1
        Mx[a], Mx[b] = (M[a], M[b])
M = bestM
Mx = np.concatenate([M, [V]])
print('FINAL %.4f' % (bestS / sum((len(m) for m in msgs))))
np.save(W + 'bestM_fast.npy', M)
print('saved bestM_fast.npy')
mp = {}
for c, sid in sym2id.items():
    mp[c] = chars[int(M[sid])]
pickle.dump({'sym2id': sym2id, 'chars': chars, 'M': M.tolist(), 'mp': mp}, open(W + 'map_fast.pkl', 'wb'))
print('done')
