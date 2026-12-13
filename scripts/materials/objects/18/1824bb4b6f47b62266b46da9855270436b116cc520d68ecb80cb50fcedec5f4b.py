"""Print all distinct (left, right) contexts for unknown single codes, excluding garbage msgs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import pickle, sys
from collections import Counter, defaultdict
import viewctx as V
msgs = V.msgs
NONDIALOG = V.NONDIALOG
TABLE = V.TABLE
SPECIAL = V.SPECIAL
DROP = V.DROP
is_lead = V.is_lead

def is_garbage(b):
    m = 0
    while m < len(b):
        x = b[m]
        if is_lead(x):
            m += 2
            continue
        if x >= 160 and x != 126:
            return True
        m += 1
    return False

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
ctx = defaultdict(Counter)
occ = Counter()
for i, (mid, b) in enumerate(msgs):
    if mid in NONDIALOG or is_garbage(b):
        continue
    ts = tokens(b)
    for j, (k, v) in enumerate(ts):
        if k != 'U':
            continue
        occ[v] += 1
        L = ts[j - 1][1] if j > 0 and ts[j - 1][0] == 'c' else 'V%02X' % ts[j - 1][1] if j > 0 and ts[j - 1][0] == 'V' else '∅'
        R = ts[j + 1][1] if j + 1 < len(ts) and ts[j + 1][0] == 'c' else 'V%02X' % ts[j + 1][1] if j + 1 < len(ts) and ts[j + 1][0] == 'V' else '∅'
        ctx[v][L, R] += 1
codes = [int(a, 16) for a in sys.argv[1:]] if len(sys.argv) > 1 else [c for c in sorted(occ) if 90 <= c <= 128]
for c in codes:
    print('==== 0x%02X  n=%d ====' % (c, occ[c]))
    for (L, R), n in ctx[c].most_common(24):
        print('   %s[%02X]%s   x%d' % (L, c, R, n))
