"""Full dump with CORRECT standalone detection (skip SJIS pairs first)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_6abebf4846'))
import emit_v3 as E
msgs = pickle.load(open(E.SRC, 'rb'))
CODES = [int(x, 16) for x in sys.argv[1:]]
import os
LIMIT = int(os.environ.get('LIM', '45'))

def scan(b):
    """return list of (byte_pos, code) that are STANDALONE (not SJIS trail)."""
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
            res.append((m, x))
            m += 1
            continue
        res.append((m, x))
        m += 1
    return res

def full(b, marks):
    out = []
    m = 0
    n = len(b)
    while m < n:
        if m in marks:
            out.append('〈%02X〉' % b[m])
            m += 1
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
            out.append('‹%02X›' % x)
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
        out.append('‹%02X›' % x)
        m += 1
    return ''.join(out)
n = 0
from collections import Counter
c_summary = Counter()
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
    sc = scan(b)
    hits = [(p, c) for p, c in sc if c in CODES]
    if not hits:
        continue
    for p, c in hits:
        c_summary[c] += 1
    marks = {p for p, c in hits}
    n += 1
    print('[%d] mid=%d  codes=%s' % (n, mid, ['%02X' % c for p, c in hits]))
    print('   RAW:', ' '.join(('%02x' % y for y in b)))
    print('   DEC:', full(b, marks))
    if n >= LIMIT:
        break
print('shown', n, 'counts:', {'%02X' % c: v for c, v in c_summary.items()})
