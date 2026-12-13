"""For each unknown code, render three variants side by side:
   A = drop 1 byte (the code)      B = drop 2 bytes (code + next)
   so we can eyeball which is right."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_7ed40d8e85'))
import emit_v3 as E
from collections import defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))
CODES = [int(x, 16) for x in sys.argv[1:]]
import os
LIMIT = int(os.environ.get('LIM', '40'))

def dec(b, drop, mode):
    """mode 1 = drop 1 byte at drop; mode 2 = drop 2 bytes."""
    out = []
    m = 0
    n = len(b)
    while m < n:
        if m == drop:
            out.append('▽')
            m += 1 if mode == 1 else 2
            continue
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
            m += 1
            continue
        if x in E.DROP2:
            m += 1
            continue
        out.append('‹%02X›' % x)
        m += 1
    return ''.join(out)

def poss(b):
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
        if x in E.MACRO:
            m += 1
            continue
        if x in CODES:
            res.append(m)
        m += 1
    return res
n = 0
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
    ps = poss(b)
    if not ps:
        continue
    n += 1
    for p in ps:
        print('mid=%-6d code=%02X' % (mid, b[p]))
        print('   A(1B):', dec(b, p, 1))
        print('   B(2B):', dec(b, p, 2))
    if n >= LIMIT:
        break
print('msgs shown', n)
