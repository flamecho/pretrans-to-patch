"""Precise variant search: for each unknown code, find plain lines that equal the
owner line with the 〓 slot spelled out (prefix+suffix must both be >= MIN chars)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle, re
sys.path.insert(0, _ptp_config.value('input_97f9147329'))
import emit_v3 as E
from collections import defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))
MARK = '〓'
MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 6

def walk_marks(b):
    """list of (byte_pos, code) for codes that render as 〓"""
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
        if x in E.VAR1:
            res.append((m, x))
            m += 1
            continue
        m += 1
    return res
owners = []
plain = []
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
    s = E.decode(b)[0].strip()
    if not s:
        continue
    if MARK in s:
        codes = [c for _, c in walk_marks(b)]
        owners.append((codes, s))
    else:
        plain.append(s)
print('owners', len(owners), 'plain', len(plain))
bycode = defaultdict(list)
for codes, s in owners:
    ks = [k for k, ch in enumerate(s) if ch == MARK]
    for k, c in zip(ks, codes):
        bycode[c].append((s, k))
for c in sorted(bycode, key=lambda t: -len(bycode[t])):
    rows = bycode[c]
    print()
    print('#' * 70)
    print('### 0x%02X   x%d' % (c, len(rows)))
    seen = set()
    for s, k in rows[:40]:
        pre, suf = (s[:k], s[k + 1:])
        if len(pre) < MIN or len(suf) < MIN:
            continue
        pat = re.compile('^' + re.escape(pre) + '(.{1,6})' + re.escape(suf) + '$')
        for t in plain:
            mm = pat.match(t)
            if not mm:
                continue
            mid2 = mm.group(1)
            key = (pre, suf, mid2)
            if key in seen:
                continue
            seen.add(key)
            print('   %s|%s|%s   =>  「%s」' % (pre[-MIN:], mid2, suf[:MIN], t[:80]))
