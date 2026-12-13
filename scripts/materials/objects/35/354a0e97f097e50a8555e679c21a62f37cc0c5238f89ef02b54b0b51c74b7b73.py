"""Dump contexts of the repurposed SJIS slots and of 0x04 / 0x05 / 0x20."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, sys
from collections import Counter
sys.path.insert(0, _ptp_config.value('input_9e6d36f33d'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
WANT = sys.argv[1:] or ['8190', '8191', '8192']
import os
LIM = int(os.environ.get('LIM', '14'))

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

def show(b, lo, hi):
    """decode the region with markers"""
    return E.decode(b[lo:hi])[0]
for h in WANT:
    code = bytes.fromhex(h)
    single = len(code) == 1
    print('================== %s ==================' % h)
    n = 0
    for i, (mid, b) in enumerate(msgs):
        if mid in E.NONDIALOG or garbage(b):
            continue
        m = 0
        hits = []
        while m < len(b):
            x = b[m]
            if E.is_lead(x):
                if b[m:m + 2] == code and (not single):
                    hits.append((m, 2))
                m += 2
                continue
            if x == 126:
                m += 2
                continue
            if single and x == code[0]:
                hits.append((m, 1))
            m += 1
        if not hits:
            continue
        s = E.decode(b)[0]
        mark = s
        for p, ln in hits[:3]:
            lo = max(0, p - 16)
            hi = min(len(b), p + 18)
            print('  mid=%-6d %s' % (mid, E.decode(b[lo:p])[0] + '〖%s〗' % h + E.decode(b[p + ln:hi])[0]))
        print('        FULL: %s' % s.strip()[:90])
        n += 1
        if n >= LIM:
            break
    print()
