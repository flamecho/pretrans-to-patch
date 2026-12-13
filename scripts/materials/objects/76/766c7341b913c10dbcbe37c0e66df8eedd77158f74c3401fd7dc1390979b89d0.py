"""Analyze byte-pair macros: <first byte> <second byte>, skipping 7E index bytes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_506e2bc10f'))
import emit_final as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))

def toks(b):
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x):
            try:
                b[m:m + 2].decode('cp932')
                out.append(('S', m, b[m:m + 2]))
                m += 2
                continue
            except Exception:
                pass
        if x == 126:
            if m + 1 < n:
                out.append(('V', m, b[m + 1]))
                m += 2
                continue
            out.append(('V', m, None))
            m += 1
            continue
        out.append(('B', m, x))
        m += 1
    return out

def render(ts):
    out = []
    for k, m, v in ts:
        if k == 'S':
            try:
                out.append(v.decode('cp932'))
            except Exception:
                out.append('?')
            continue
        if k == 'V':
            out.append('[%s]' % (E.VT[v] if v is not None and v < len(E.VT) else '?7E'))
            continue
        x = v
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

def lab(k):
    if k is None:
        return 'END'
    if isinstance(k, str):
        return 'SJIS'
    if isinstance(k, bytes):
        return 'SJIS'
    return '%02x' % k
first = int(sys.argv[1], 16)
cnt = Counter()
ctxs = defaultdict(list)
occ = 0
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
    for i, (k, m, v) in enumerate(ts):
        if k != 'B' or not isinstance(v, int) or v != first:
            continue
        occ += 1
        nxt = None
        if i + 1 < len(ts):
            nk, nm, nv = ts[i + 1]
            nxt = nv if nk != 'S' else 'SJIS'
        cnt[nxt] += 1
        s = render(ts)
        if len(ctxs[nxt]) < 8 and s not in ctxs[nxt]:
            ctxs[nxt].append((mid, s))
print('### first byte 0x%02X  total %d   (glossary[0x%02X]=%s)' % (first, occ, first, E.VT[first] if first < len(E.VT) else '-'))
for k, n in cnt.most_common():
    print('  second=%-6s x%-5d' % (lab(k), n))
print()
for k, n in cnt.most_common(6):
    print('--- second=0x%s (%d) ---' % (lab(k), n))
    for mid, s in ctxs[k]:
        print('    [%d] %s' % (mid, s[:105]))
