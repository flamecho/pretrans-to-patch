"""Census of every byte that is not yet mapped to a character."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
from collections import Counter
sys.path.insert(0, _ptp_config.value('input_ed6002a5d8'))
import emit_v5 as E
KNOWN = set(E.TABLE) | set(E.SPECIAL) | set(E.MACRO) | {7, 11, 8, 9, 122, 116, 103, 126, 0, 1, 2, 3, 4, 10, 32, 125, 128}
msgs = pickle.load(open(_ptp_config.value('input_a8123372d1'), 'rb'))
cnt = Counter()
ex = {}

def garbage(b):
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
    return hi >= 3
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    if garbage(b):
        continue
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x == 126:
            m += 2
            continue
        if x not in KNOWN:
            cnt[x] += 1
            if x not in ex and len(b) > 4:
                lo = max(0, m - 16)
                hi = min(n, m + 16)
                ex[x] = (mid, E.decode(b[lo:m])[0] + '【%02X】' % x + E.decode(b[m + 1:hi])[0])
        m += 1
print('unmapped code units:', sum(cnt.values()), 'distinct', len(cnt))
for c, k in cnt.most_common(40):
    mid, s = ex.get(c, (0, ''))
    print('  0x%02X x%-5d mid=%-6d %s' % (c, k, mid, s[:70]))
