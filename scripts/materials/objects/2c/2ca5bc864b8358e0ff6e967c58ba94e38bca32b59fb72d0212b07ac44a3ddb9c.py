raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math, pickle, random, sys
import numpy as np
random.seed(42)
np.random.seed(42)
msgs = json.load(open(_ptp_config.value('input_b230509439')))
lm = pickle.load(open(_ptp_config.value('input_77912ed058'), 'rb'))
uni = lm['uni']
FLOOR = lm['FLOOR']
chars = sorted([c for c in uni if c != '\n'])
chidx = {c: i for i, c in enumerate(chars)}
V = len(chars)
print('model chars:', V)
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
print('cipher symbols:', len(sym2id), 'tokens:', len(tokens))
NW = V
dim = V + 1
LP = np.full((dim, dim), FLOOR, dtype=np.float32)
for (a, b), v in lm['logbi_keys']:
    if a == '\n' or b == '\n':
        continue
    LP[chidx[a], chidx[b]] = v
for j, c in enumerate(chars):
    base = math.log(uni[c] + 0.5) - math.log(sum(uni.values()))
    LP[:, j] = np.maximum(LP[:, j], base - 3.0)
    LP[j, :] = np.maximum(LP[j, :], base - 3.0)
LP[V, V] = math.log(0.9)
for j in range(V):
    LP[V, j] = max(base_j, 0) if False else LP[V, j]
for j, c in enumerate(chars):
    LP[V, j] = math.log((uni[c] + 0.5) / (sum(uni.values()) + 0.5 * V))
for j in range(dim):
    LP[j, V] = FLOOR
LP[V, V] = 0.0
cnt = collections.Counter()
a = tokens[0]
b = None
for t in tokens[1:]:
    b = t
    cnt[a, b] += 1
    a = b
cids = [s for s in sym2id]
cid2ix = {s: i for i, s in enumerate(cids)}
NB = collections.defaultdict(list)
for (x, y), n in cnt.items():
    NB[x].append((y, n))
print('cipher bigram pairs:', len(cnt))
mapping = np.array([chidx.get(chars[i], i % V) for i in range(V)])
cf = collections.Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cf[c] += 1
codes_by_freq = [c for c, _ in cf.most_common()]
chars_by_freq = [c for c, _ in sorted(((c, n) for c, n in uni.items() if c != '\n'), key=lambda x: -x[1])]
mapping = {}
for i, c in enumerate(codes_by_freq):
    mapping[c] = chars_by_freq[i % len(chars_by_freq)]
M = np.zeros(len(cids), dtype=np.int32)
for i, s in enumerate(cids):
    M[i] = chidx[mapping[s]]
nbs = []
for s in cids:
    lst = NB.get(s, [])
    idx = []
    cnts = []
    dirs = []
    for y, n in lst:
        if y == -1:
            idx.append(dim - 1)
            cnts.append(n)
            dirs.append(0)
        else:
            idx.append(cid2ix[y])
            cnts.append(n)
            dirs.append(1)
    nbs.append((np.array(idx, dtype=np.int32), np.array(cnts, dtype=np.float32), np.array(dirs, dtype=np.int8)))

def total_score():
    s = 0.0
    for i, sym in enumerate(cids):
        mi = M[i]
        idx, cs, dirs = nbs[i]
        mvals = M[idx] if -1 not in [y for y, _ in NB.get(sym, [])] else None
    tot = 0.0
    for (x, y), n in cnt.items():
        cx = '\n' if x == -1 else chars[M[cid2ix[x]]]
        cy = '\n' if y == -1 else chars[M[cid2ix[y]]]
        if x == -1 and y == -1:
            continue
        if x == -1:
            tot += n * LP[dim - 1, chidx[cy]] if cy != '\n' else 0
        elif y == -1:
            tot += n * LP[chidx[cx], dim - 1]
        else:
            tot += n * LP[chidx[cx], chidx[cy]]
    return tot
print('init score:', total_score())
json.dump({'cids': cids, 'M': M.tolist()}, open(_ptp_config.value('input_d772b41373'), 'w'))
