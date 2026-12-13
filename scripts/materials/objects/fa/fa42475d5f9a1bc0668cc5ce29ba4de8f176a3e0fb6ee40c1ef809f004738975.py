raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random
import numpy as np
random.seed(9)
np.random.seed(9)
D = pickle.load(open(_ptp_config.value('input_ee5bf44589'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = D['uni']
blocks = pickle.load(open(_ptp_config.value('input_45ddd9f805'), 'rb'))
prev_map = pickle.load(open(_ptp_config.value('input_19f4d1a00c'), 'rb'))['mapping']
vidx_set = set(D['uni'])

def toks_of(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    ch = b[m:m + 2].decode('cp932')
                    if ch in vidx_set:
                        out.append(('s', ch))
                except Exception:
                    pass
                m += 2
                continue
        out.append(('c', x))
        m += 1
    return out
cnt = __import__('collections').Counter()
for b in blocks:
    for k, t in toks_of(b):
        if k == 'c':
            cnt[t] += 1
top = [c for c in range(256) if cnt[c] >= 800]
print('codes', len(top), 'coverage %.1f%%' % (100 * sum((cnt[c] for c in top)) / sum(cnt.values())))
cands = [chr(o) for o in range(12353, 12439)] + list('、。，．・「」『』（）ー…‥！？〜～％＆\u30000123456789')
cands = [c for c in cands if c in vidx_set]
vocab = sorted({a for a, b in bi} | {b for a, b in bi} | set(uni))
vidx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)
K = len(cands)
N = len(top)
ci = {c: i for i, c in enumerate(cands)}
Ncc = np.zeros((256, 256))
R = np.zeros((256, V))
S = np.zeros((256, V))
for b in blocks:
    ts = toks_of(b)
    prev = None
    for k, t in ts:
        cur = ('c', t) if k == 'c' else ('s', t)
        if prev is not None:
            a, b2 = (prev, cur)
            if a[0] == 'c' and b2[0] == 'c':
                Ncc[a[1], b2[1]] += 1
            elif a[0] == 'c' and b2[0] == 's':
                R[a[1], vidx[b2[1]]] += 1
            elif a[0] == 's' and b2[0] == 'c':
                S[b2[1], vidx[a[1]]] += 1
        prev = cur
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
A = Ncc[np.ix_(top, top)].astype(float)
CONST = (R[top] @ LPvc + S[top] @ LPcv.T + LAM * LPuni).astype(float)
ANCHORS = {55: 'の', 15: 'い', 19: 'か', 51: 'な', 89: 'ん', 56: 'は', 48: 'で', 52: 'に', 49: 'と', 10: '、', 18: 'お', 23: 'さ', 29: 'く', 83: 'り', 40: 'た', 14: 'そ'}

def total(M):
    Q = LPcc[M]
    return 2.0 * float(np.sum((A @ Q)[np.arange(N), M])) + float(np.sum(CONST[np.arange(N), M]))
anch = {i: ci[ANCHORS[c]] for i, c in enumerate(top) if c in ANCHORS}
free = [i for i in range(N) if i not in anch]
used = set(anch.values())
M = np.zeros(N, dtype=int)
for i, x in anch.items():
    M[i] = x
avail = [x for x in range(K) if x not in used]
for i in free:
    c = top[i]
    if c in prev_map and prev_map[c] in ci and (ci[prev_map[c]] in avail):
        x = ci[prev_map[c]]
        M[i] = x
        avail.remove(x)
for i in free:
    if M[i] == 0 and 0 not in used and (0 in avail):
        pass
for i in free:
    if M[i] in used and M[i] not in anch.values():
        pass
leftover = [i for i in free if M[i] == 0 or list(M).count(M[i]) > 1]
for i in leftover:
    if avail:
        M[i] = avail.pop()
print('hot-start score %.1f' % total(M), flush=True)
best = M.copy()
bestsc = total(M)
cur = M.copy()
cursc = bestsc
T0, T1 = (5.0, 0.02)
ITERS = 150000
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
    if step % 30000 == 0:
        print('  step %d T=%.3f cur=%.1f best=%.1f' % (step, T, cursc, bestsc), flush=True)
M = best.copy()
cursc = bestsc
for _ in range(50):
    imp = False
    Sm = 2.0 * (A @ LPcc[M]) + CONST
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
            Sm = 2.0 * (A @ LPcc[M]) + CONST
        else:
            M[i], M[j] = (M[j], M[i])
    if not imp:
        break
mapping = {top[i]: cands[M[i]] for i in range(N)}
pickle.dump({'mapping': mapping, 'score': cursc, 'top': top, 'cnt': cnt}, open(_ptp_config.value('input_7acf5ac5ac'), 'wb'), -1)
print('BEST %.1f' % cursc)
for c in sorted(mapping, key=lambda c: -cnt[c]):
    print('  %02x %-7d -> %s' % (c, int(cnt[c]), mapping[c]))
