"""Probe remaining unknown codes: raw bytes + decoded context + neighbour probe char."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_71ca95b43f'))
import emit_v3 as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))
UNK = sorted(set(E.VAR1) - set(E.MACRO))

def walk(b):
    """positions of remaining unknown codes (7e/67/7a handled)."""
    res = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            if m + 1 < n:
                try:
                    b[m:m + 2].decode('cp932')
                    m += 2
                    continue
                except Exception:
                    pass
            m += 1
            continue
        if x == 126:
            m += 2 if m + 1 < n else 1
            continue
        if x == 103:
            m += 2 if m + 1 < n else 1
            continue
        if x == 122:
            m += 2 if m + 1 < n else 1
            continue
        if x in UNK:
            res.append(m)
        m += 1
    return res

def ctx_str(b, pos, width=8):
    out = []
    m = 0
    n = len(b)
    marks = {}
    while m < n:
        x = b[m]
        if x == 126 and m + 1 < n:
            idx = b[m + 1]
            out.append('〔%s〕' % (E.VT[idx] if idx < len(E.VT) else '?'))
            m += 2
            continue
        if x == 103:
            nf = b[m + 1] if m + 1 < n else None
            out.append('〔%s〕' % E.NAMEFORM.get(nf, E.NAME_DEFAULT))
            m += 2 if m + 1 < n else 1
            continue
        if x == 122:
            out.append('〔同行〕')
            m += 2 if m + 1 < n else 1
            continue
        if x in E.MACRO:
            out.append('〔%s〕' % E.MACRO[x])
            m += 1
            continue
        if E.is_lead(x):
            if m + 1 < n:
                try:
                    out.append(b[m:m + 2].decode('cp932'))
                    m += 2
                    continue
                except Exception:
                    pass
            m += 1
            continue
        if x in E.DROP1:
            m += 1
            continue
        if x in E.SPECIAL:
            out.append(E.SPECIAL[x])
            m += 1
            continue
        if x in E.TABLE and E.TABLE[x]:
            out.append(E.TABLE[x])
            m += 1
            continue
        if x in E.VAR1:
            out.append('★' if m == pos else '◯')
            m += 1
            continue
        if x in E.DROP2:
            m += 1
            continue
        out.append('▩')
        m += 1
    return ''.join(out)
agg = defaultdict(lambda: {'n': 0, 'next': Counter(), 'ctx': [], 'raw': []})
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    if hi >= 3:
        continue
    for p in walk(b):
        c = b[p]
        a = agg[c]
        a['n'] += 1
        nxt = b[p + 1] if p + 1 < len(b) else None
        a['next']['%02x' % nxt if nxt is not None else 'EOF'] += 1
        s = ctx_str(b, p)
        if len(a['ctx']) < 10 and s not in a['ctx']:
            a['ctx'].append(s)
        if len(a['raw']) < 6:
            lo = max(0, p - 6)
            hi2 = min(len(b), p + 6)
            a['raw'].append((mid, ' '.join(('%02x' % y for y in b[lo:hi2]))))
print('=== remaining unknown codes ===')
for c in sorted(agg, key=lambda k: -agg[k]['n']):
    a = agg[c]
    print('0x%02X  x%-4d next: %s' % (c, a['n'], ', '.join(('%s:%d' % t for t in a['next'].most_common(5)))))
print()
CODES = [int(x, 16) for x in sys.argv[1:]] or sorted(agg, key=lambda k: -agg[k]['n'])[:14]
for c in CODES:
    if c not in agg:
        continue
    a = agg[c]
    print('=' * 74)
    print('### 0x%02X  x%d   next=%s' % (c, a['n'], dict(a['next'])))
    for mid, rw in a['raw']:
        print('   RAW mid=%d : %s' % (mid, rw))
    for s in a['ctx']:
        print('   DEC:', s[:110])
