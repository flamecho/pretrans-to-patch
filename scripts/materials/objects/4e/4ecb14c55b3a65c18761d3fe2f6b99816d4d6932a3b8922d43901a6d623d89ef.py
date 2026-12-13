"""Successor-byte profile for standalone codes, with correct lead-byte handling."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_0f6fb6eb12'))
import emit_final as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))

def toks(b):
    """list of ('S',2bytes) / ('B',byte) with correct cp932 pairing"""
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            try:
                b[m:m + 2].decode('cp932')
                out.append(('S', b[m:m + 2]))
                m += 2
                continue
            except Exception:
                pass
            out.append(('B', x))
            m += 1
            continue
        out.append(('B', x))
        m += 1
    return out
succ = defaultdict(Counter)
occ = Counter()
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
    ts = toks(b)
    for i, (k, v) in enumerate(ts):
        if k != 'B' or not (90 <= v <= 128 or v in (103, 122, 126)):
            continue
        occ[v] += 1
        if i + 1 < len(ts):
            nk, nv = ts[i + 1]
            succ[v][nv if nk == 'B' else nv] += 1
        else:
            succ[v]['|END'] += 1

def lab(t):
    if isinstance(t, str):
        return t
    if isinstance(t, bytes):
        try:
            return 'S:' + t.decode('cp932')
        except Exception:
            return 'S:' + t.hex()
    return '%02x' % t
print('code  occ   top successors')
for c in sorted(occ):
    top = succ[c].most_common(8)
    print('0x%02X %5d  %s' % (c, occ[c], ', '.join(('%s:%d' % (lab(k), n) for k, n in top))))
