"""Position + context analysis for DROP1 codes (may be real chars: brackets, small kana)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_1d084eef10'))
import emit_v3 as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))
CODES = sorted(E.DROP1 - {0, 7, 11})
agg = defaultdict(lambda: {'n': 0, 'pos': Counter(), 'next': Counter(), 'prev': Counter(), 'ctx': []})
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
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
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
        if x == 126 and m + 1 < n:
            out.append('〔%s〕' % (E.VT[b[m + 1]] if b[m + 1] < len(E.VT) else '?'))
            m += 2
            continue
        if x == 103:
            out.append('〔主〕')
            m += 2 if m + 1 < n else 1
            continue
        if x == 122:
            out.append('〔同〕')
            m += 2 if m + 1 < n else 1
            continue
        if x in E.MACRO:
            out.append('〔%s〕' % E.MACRO[x])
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
            out.append('〓')
            m += 1
            continue
        if x in E.DROP1:
            out.append('【%02X】' % x)
            m += 1
            continue
        if x in E.DROP2:
            m += 1
            continue
        out.append('?%02X?' % x)
        m += 1
    s = ''.join(out)
    for c in CODES:
        tag = '【%02X】' % c
        for k in range(len(s)):
            if s.startswith(tag, k):
                a = agg[c]
                a['n'] += 1
                a['pos']['first' if k == 0 else 'last' if k + 4 >= len(s) else 'mid'] += 1
                a['prev'][s[max(0, k - 2):k]] += 1
                a['next'][s[k + 4:k + 6]] += 1
                if len(a['ctx']) < 8 and s not in a['ctx']:
                    a['ctx'].append(s[:100])
                break
print('=== DROP1 codes ===')
for c in CODES:
    a = agg[c]
    if not a['n']:
        print('0x%02X  (none)' % c)
        continue
    print('0x%02X  x%-5d pos=%s' % (c, a['n'], dict(a['pos'])))
    print('        next: %s' % ', '.join(('%r:%d' % t for t in a['next'].most_common(6))))
print()
for c in CODES:
    a = agg[c]
    if not a['n']:
        continue
    print('=' * 72)
    print('### 0x%02X  x%d' % (c, a['n']))
    for s in a['ctx']:
        print('   ', s)
