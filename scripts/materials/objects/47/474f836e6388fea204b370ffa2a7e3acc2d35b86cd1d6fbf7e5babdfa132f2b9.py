"""Dump full contexts & position histograms for unknown codes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_2a1090e8c6'))
import emit_final as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))

def tokens(b):
    ts = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            try:
                b[m:m + 2].decode('cp932')
                ts.append(('S', b[m:m + 2]))
                m += 2
                continue
            except Exception:
                pass
        ts.append(('B', x))
        m += 1
    return ts

def render(ts, mark):
    """render tokens; token index == mark -> 【CODE】 ; 2-byte macros shown as 〔esc:idx〕"""
    out = []
    for i, (k, v) in enumerate(ts):
        if i == mark:
            out.append('【%02X】' % v)
            continue
        if k == 'S':
            try:
                out.append(v.decode('cp932'))
            except Exception:
                out.append('?')
            continue
        x = v
        if x == 126:
            out.append('〔7E}')
            continue
        if x in E.DROP1:
            continue
        if x in E.SPECIAL:
            out.append(E.SPECIAL[x])
            continue
        if x in E.TABLE and E.TABLE[x]:
            out.append(E.TABLE[x])
            continue
        out.append('{%02X}' % x)
    return ''.join(out)
pos = defaultdict(Counter)
tally = Counter()
ctxs = defaultdict(list)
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
    ts = tokens(b)
    for i, (k, v) in enumerate(ts):
        if k != 'B' or not 90 <= v <= 128:
            continue
        tally[v] += 1
        nxt = ''
        if i + 1 < len(ts):
            nk, nv = ts[i + 1]
            nxt = '%02x' % nv if nk == 'B' else 'SJIS'
        else:
            nxt = 'END'
        pos[v][nxt] += 1
        if len(ctxs[v]) < 14:
            ctxs[v].append(render(ts, i))
print('code n   next-bytes')
for c in sorted(tally, key=lambda z: -tally[z]):
    print('0x%02X %5d  %s' % (c, tally[c], ', '.join(('%s:%d' % t for t in pos[c].most_common(7)))))
CODES = [int(a, 16) for a in sys.argv[1:]] or sorted(tally, key=lambda z: -tally[z])[:12]
for c in CODES:
    print()
    print('=' * 72)
    print('### 0x%02X  n=%d' % (c, tally[c]))
    seen = set()
    for s in ctxs[c]:
        if s in seen:
            continue
        seen.add(s)
        print('   ', s[:130])
