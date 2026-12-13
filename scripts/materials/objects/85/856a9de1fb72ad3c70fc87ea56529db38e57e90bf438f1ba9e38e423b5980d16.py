"""Precise occurrence dump: mid, index, full raw, full decoded."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_c33dde689d'))
import emit_final as E
from collections import Counter
msgs = pickle.load(open(E.SRC, 'rb'))
raww = {}
for i, (mid, b) in enumerate(msgs):
    raww.setdefault(mid, []).append((i, b))

def positions(b, code):
    """standalone positions of code (not trail byte, not 7e index)"""
    out = []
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
        if x == code:
            out.append(m)
        m += 1
    return out

def dec(b):
    return E.decode(b)[0]
codes = [int(a, 16) for a in sys.argv[1:]]
limit = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 100
for code in codes:
    print('#' * 74)
    print('### code 0x%02X   (glossary[0x%02X]=%s)' % (code, code, E.VT[code] if code < len(E.VT) else '-'))
    seen = 0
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
        ps = positions(b, code)
        if not ps:
            continue
        raw = ' '.join(('%02x' % x for x in b))
        print(' mid=%-6d pos=%-3s len=%-3d' % (mid, ps, len(b)))
        print('   RAW: %s' % raw[:200])
        print('   DEC: %s' % dec(b)[:200])
        seen += 1
        if seen >= limit:
            break
