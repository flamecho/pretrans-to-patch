"""Solve unknown single codes with a bigram LM built from the decoded corpus."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, sys, math
from collections import Counter, defaultdict
import viewctx as V
msgs = V.msgs
NONDIALOG = V.NONDIALOG
TABLE = V.TABLE
SPECIAL = V.SPECIAL
DROP = V.DROP
is_lead = V.is_lead

def tokens(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if is_lead(x):
            try:
                out.append(('c', b[m:m + 2].decode('cp932')))
            except Exception:
                out.append(('c', '▩'))
            m += 2
            continue
        if x == 126 and m + 1 < len(b):
            out.append(('V', b[m + 1]))
            m += 2
            continue
        if x in DROP:
            m += 1
            continue
        if x in SPECIAL:
            out.append(('c', SPECIAL[x]))
            m += 1
            continue
        if x in TABLE and TABLE[x]:
            out.append(('c', TABLE[x]))
            m += 1
            continue
        out.append(('U', x))
        m += 1
    return out
alltok = [tokens(b) for mid, b in msgs if mid not in NONDIALOG]
bi = Counter()
uni = Counter()
for ts in alltok:
    prev = None
    for k, v in ts:
        if k != 'c':
            prev = None
            continue
        uni[v] += 1
        if prev is not None:
            bi[prev, v] += 1
        prev = v
tot = sum(uni.values())
print('known chars', tot, 'bigrams', len(bi))
Lc = defaultdict(Counter)
Rc = defaultdict(Counter)
occ = Counter()
for ts in alltok:
    for i, (k, v) in enumerate(ts):
        if k != 'U':
            continue
        occ[v] += 1
        if i > 0 and ts[i - 1][0] == 'c':
            Lc[v][ts[i - 1][1]] += 1
        if i + 1 < len(ts) and ts[i + 1][0] == 'c':
            Rc[v][ts[i + 1][1]] += 1
CAND = [c for c, _ in uni.most_common() if c not in ('▩',)]
print('candidates', len(CAND))

def score(code, X):
    s = 0.0
    for L, n in Lc[code].items():
        s += n * (bi.get((L, X), 0) + 0.02) / (uni.get(L, 0) + 0.02 * len(CAND))
    for R, n in Rc[code].items():
        s += n * (bi.get((X, R), 0) + 0.02) / (uni.get(X, 0) + 0.02 * len(CAND))
    return s
out = {}
for code, n in occ.most_common():
    if n < 2:
        continue
    best = sorted(CAND, key=lambda X: -score(code, X))[:6]
    out[code] = (n, best)
    print('0x%02X n=%d  ->  %s' % (code, n, ' '.join(best)))
pickle.dump(out, open('unknown_solved.pkl', 'wb'))
