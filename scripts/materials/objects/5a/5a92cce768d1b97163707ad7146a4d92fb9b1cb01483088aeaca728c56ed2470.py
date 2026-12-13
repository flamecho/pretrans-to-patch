"""Locate the last few unresolved codes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
sys.path.insert(0, _ptp_config.value('input_d95ea5188d'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
TARGETS = {107, 110, 117}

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
    if mid in E.NONDIALOG or garbage(b):
        continue
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if x in E.DROP2B:
            m += 2
            continue
        if x in (122, 116):
            m += 2
            continue
        if x in E.LOOK_NEXT:
            m += 1
            continue
        if x in E.MACRO:
            m += 1
            continue
        if x == 126:
            m += 2
            continue
        if x == 103:
            m += 2
            continue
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
        if x in TARGETS:
            lo = max(0, m - 16)
            hi = min(n, m + 16)
            print('code 0x%02X  mid=%d  off=%d' % (x, mid, m))
            print('   RAW: %s' % ' '.join(('%02x' % z for z in b[lo:hi])))
            print('   DEC: %s' % E.decode(b)[0][:90])
            print()
        m += 1
