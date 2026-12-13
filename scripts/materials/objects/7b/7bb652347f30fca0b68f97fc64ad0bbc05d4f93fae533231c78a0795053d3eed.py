"""Characterise a code: where does it sit inside the message, and what distinct
message shapes does it occur in?"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
from collections import Counter
sys.path.insert(0, _ptp_config.value('input_444026c993'))
import emit_v5 as E
E.SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…', 7: '。', 11: '？', 8: '「', 9: '」'}
E.DROP1 = set()
msgs = pickle.load(open(_ptp_config.value('input_6d4792e09e'), 'rb'))
code = int(sys.argv[1], 16)

def units(b):
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            out.append(b[m:m + 2])
            m += 2
            continue
        if x == 126:
            out.append(b[m:m + 2])
            m += 2
            continue
        out.append(bytes([x]))
        m += 1
    return out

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
pos = Counter()
shapes = Counter()
samples = {}
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    if garbage(b):
        continue
    us = units(b)
    idx = [i for i, u in enumerate(us) if u == bytes([code])]
    if not idx:
        continue
    for i in idx:
        pos['first' if i == 0 else 'last' if i == len(us) - 1 else 'mid'] += 1
    shapes[tuple((u.hex() for u in us))] += 1
print('0x%02X position distribution: %s' % (code, dict(pos)))
print('distinct message shapes:', len(shapes))
for sh, n in shapes.most_common(18):
    mid, b = next(((m, bb) for m, bb in msgs if tuple((u.hex() for u in units(bb))) == sh))
    print('  x%-4d mid=%-6d %s' % (n, mid, E.decode(b)[0][:80]))
    print('        RAW: %s' % ' '.join(sh))
