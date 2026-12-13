"""For every line containing an unknown code, search all messages for a variant
where that slot is spelled out (the trick that solved 0x6F=思い出)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle, re
sys.path.insert(0, _ptp_config.value('input_678fd7e89d'))
import emit_v3 as E
from collections import defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))
UNK = sorted(set(E.VAR1) - set(E.MACRO))
MARK = '〓'
lines = []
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
    if s:
        lines.append(s)
plain = [s for s in lines if MARK not in s]
print('lines', len(lines), 'plain', len(plain))
import unicodedata

def norm(s):
    return s

def search(prefix, suffix, minmid=1, maxmid=4):
    pat = re.compile(re.escape(prefix) + '(.{%d,%d}?)' % (minmid, maxmid) + re.escape(suffix))
    out = []
    for s in plain:
        for mm in pat.finditer(s):
            out.append(mm.group(0))
    return out
want = defaultdict(list)
for s in lines:
    if MARK not in s:
        continue
    for k, ch in enumerate(s):
        if ch != MARK:
            continue
        pre = s[max(0, k - 6):k]
        suf = s[k + 1:k + 7]
        want[pre, suf].append(s)
print('distinct contexts:', len(want))
res = []
for (pre, suf), owners in want.items():
    if not suf:
        continue
    hits = search(pre, suf)
    hitset = set(hits)
    for h in sorted(hitset, key=lambda t: len(t))[:3]:
        res.append((len(owners), pre, suf, h, owners[0][:80]))
res.sort(key=lambda t: -t[0])
for n, pre, suf, h, ex in res[:120]:
    print('x%-3d  ...%s[%s]%s...   <= %s' % (n, pre, h, suf, ex))
