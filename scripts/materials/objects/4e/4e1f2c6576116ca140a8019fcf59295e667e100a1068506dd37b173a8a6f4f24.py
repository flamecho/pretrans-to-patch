"""Dump every message containing a standalone 0x79 plus its raw bytes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_d2e63ccf35'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))

def garbage(b):
    m = 0
    hi = 0
    while m < len(b):
        x = b[m]
        if E.is_lead(x):
            m += 2
            continue
        if x == 126:
            m += 2
            continue
        if x >= 160:
            hi += 1
        m += 1
    return hi >= 2

def has79(b):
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
        if x == 121:
            return m
        m += 1
    return None
n = 0
for i, (mid, b) in enumerate(msgs):
    if mid in E.NONDIALOG or garbage(b):
        continue
    p = has79(b)
    if p is None:
        continue
    n += 1
    lo = max(0, p - 22)
    hi = min(len(b), p + 22)
    print('%2d mid=%-6d %s' % (n, mid, E.decode(b)[0].strip()[:70]))
    print('     RAW: %s' % ' '.join(('%02x' % z for z in b[lo:hi])))
    print('     next4: %s' % ' '.join(('%02x' % z for z in b[p:p + 4])))
print('total', n)
