"""trigram 精修：对中低频码用 lm2 的 trigram 重新打分（bigram 解为初值）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, collections, random, time
import numpy as np
W = _ptp_config.value('input_acd4b87a33')
msgs = json.load(open(W + 'full_msgs_v4.json', encoding='utf-8'))
L = pickle.load(open(W + 'lm2.pkl', 'rb'))
uni = L['uni']
loguni = L['loguni']
FLOOR = L['FLOOR']
logbi = L['logbi']
logtri = L['logtri']
chars = sorted(uni.keys())
chidx = {c: i for i, c in enumerate(chars)}
V = len(chars)
D = pickle.load(open(W + 'map_fast.pkl', 'rb'))
sym2id = D['sym2id']
M = np.array(D['M'], dtype=np.int64)
NS = len(sym2id)
BND = NS
print('NS', NS, 'V', V)
tk = []
for m in msgs:
    tk.append(BND)
    for c in m:
        tk.append(BND if c == '0a' else sym2id[c])
tk.append(BND)
N = len(tk)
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
KANA = set()
for c, sid in sym2id.items():
    j = ((int(c, 16) >> 8) - 129) * 256 + (int(c, 16) & 255) + 80
    if 0 <= j < len(seq) and 12353 <= ord(seq[j]) <= 12438:
        KANA.add(sid)
FRZ = set(KANA)
for extra in ('8124', '8e13'):
    if extra in sym2id:
        FRZ.add(sym2id[extra])
occ = collections.defaultdict(list)
for i, t in enumerate(tk):
    if t < NS:
        occ[t].append(i)
freq = {u: len(v) for u, v in occ.items()}
Mx = np.concatenate([M, [V]])

def setcode(u, c):
    Mx[u] = c
    M[u] = c

def tri_score(c, ctx):
    """ctx = (p2,p1,n1,n2) 的 char 值"""
    p2, p1, n1, n2 = ctx
    t1 = logtri.get((p2, p1, c))
    s = t1 if t1 is not None else logbi.get((p1, c), FLOOR) - 1.5
    t2 = logtri.get((p1, c, n1))
    s += t2 if t2 is not None else logbi.get((c, n1), FLOOR) - 1.5
    t3 = logtri.get((c, n1, n2))
    s += t3 if t3 is not None else logbi.get((n1, n2), FLOOR) - 1.5
    return s

def contexts(u, cap=150):
    out = []
    for i in occ[u]:
        if i < 2 or i + 2 >= N:
            continue
        out.append((Mx[tk[i - 2]], Mx[tk[i - 1]], Mx[tk[i + 1]], Mx[tk[i + 2]]))
        if len(out) >= cap:
            break
    return out

def score_ctx(ctx, c):
    p2, p1, n1, n2 = ctx
    t1 = logtri.get((p2, p1, c))
    s = t1 if t1 is not None else logbi.get((p1, c), FLOOR) - 1.5
    t2 = logtri.get((p1, c, n1))
    s += t2 if t2 is not None else logbi.get((c, n1), FLOOR) - 1.5
    t3 = logtri.get((c, n1, n2))
    s += t3 if t3 is not None else logbi.get((n1, n2), FLOOR) - 1.5
    return s

def score_char(u, c):
    return sum((score_ctx(x, c) for x in contexts(u)))

def bi_score_char(u, c):
    tot = 0.0
    for i in occ[u]:
        if i > 0:
            tot += logbi.get((Mx[tk[i - 1]], c), FLOOR)
        if i + 1 < N:
            tot += logbi.get((c, Mx[tk[i + 1]]), FLOOR)
    return tot
cand_pool = [chidx[c] for c in sorted(chars, key=lambda x: -uni[x])[:200]]
t0 = time.time()
order = [u for u in occ if u not in FRZ and freq[u] <= 200]
random.seed(3)
random.shuffle(order)
print('polish targets', len(order))
changed = 0
for k, u in enumerate(order):
    cur = M[u]
    ctxs = contexts(u)
    if not ctxs:
        continue
    best = cur
    bsc = sum((score_ctx(x, cur) for x in ctxs))
    for c in cand_pool:
        if c == cur:
            continue
        s = sum((score_ctx(x, c) for x in ctxs))
        if s > bsc:
            bsc = s
            best = c
    if best != cur:
        setcode(u, best)
        changed += 1
    if k % 300 == 0:
        print('  ', k, '/', len(order), 'changed', changed, '%.0fs' % (time.time() - t0), flush=True)
print('changed', changed)
np.save(W + 'bestM_polished.npy', M)
pickle.dump({'sym2id': sym2id, 'chars': chars, 'M': M.tolist()}, open(W + 'map_polished.pkl', 'wb'))
print('saved')
