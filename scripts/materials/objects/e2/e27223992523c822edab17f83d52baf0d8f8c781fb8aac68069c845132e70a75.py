"""Enumerate codes that still produce 〓 (7e index byte must be consumed)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_df0908e5d8'))
import emit_final as E
from collections import Counter, defaultdict
msgs = pickle.load(open(E.SRC, 'rb'))

def walk(b):
    """yield (kind, m, code) for every byte that emit_final cannot render."""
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
            if m + 1 >= n:
                yield ('7E_TAIL', m, 126)
                m += 1
                continue
            idx = b[m + 1]
            if idx >= len(E.VT):
                yield ('7E_OOB', m, 126)
            m += 2
            continue
        if x == 103:
            if m + 1 < n and b[m + 1] == 2:
                m += 2
                continue
            yield ('67_OTHER', m, 103)
            m += 2 if m + 1 < n else 1
            continue
        if x in E.VAR1:
            yield ('VAR1', m, x)
            m += 1
            continue
        m += 1

def dec_mark(b, marks):
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if m in marks:
            out.append('【%02X】' % x)
            if x in (126, 103):
                m += 2 if m + 1 < n else 1
            else:
                m += 1
            continue
        if x == 126:
            if m + 1 < n:
                idx = b[m + 1]
                out.append('[%s]' % (E.VT[idx] if idx < len(E.VT) else '??'))
                m += 2
                continue
            out.append('[?]')
            m += 1
            continue
        if x == 103:
            if m + 1 < n:
                out.append('[元宮あかね]' if b[m + 1] == 2 else '[?67:%02X]' % b[m + 1])
                m += 2
                continue
            out.append('[?]')
            m += 1
            continue
        if E.is_lead(x):
            if m + 1 < n:
                try:
                    out.append(b[m:m + 2].decode('cp932'))
                    m += 2
                    continue
                except Exception:
                    pass
            m += 1
            continue
        if x in E.DROP1:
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
        if x in E.DROP2:
            m += 1
            continue
        out.append('?%02X?' % x)
        m += 1
    return ''.join(out)
cnt = Counter()
samples = defaultdict(list)
raws = defaultdict(list)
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
    hits = list(walk(b))
    if not hits:
        continue
    marks = {m for _, m, _ in hits}
    s = dec_mark(b, marks)
    for k, m, code in hits:
        key = (code, k)
        cnt[key] += 1
        if len(samples[key]) < 14 and s not in samples[key]:
            samples[key].append(s)
        if len(raws[key]) < 8:
            lo = max(0, m - 5)
            hi2 = min(len(b), m + 7)
            raws[key].append((mid, ' '.join(('%02x' % y for y in b[lo:hi2]))))
print('=== remaining 〓 sources ===')
tot = 0
for (code, k), n in sorted(cnt.items(), key=lambda t: -t[1]):
    print('  0x%02X  %-9s  x%d' % (code, k, n))
    tot += n
print('total:', tot)
CODES = [int(a, 16) for a in sys.argv[1:]] or [c for c, k in sorted(cnt, key=lambda t: -cnt[t])[:12]]
for code in CODES:
    for k in ('VAR1', '67_OTHER', '7E_OOB', '7E_TAIL'):
        key = (code, k)
        if key not in cnt:
            continue
        print()
        print('=' * 72)
        print('### 0x%02X (%s)  x%d' % (code, k, cnt[key]))
        for mid, rw in raws[key]:
            print('   RAW mid=%d : %s' % (mid, rw))
        for s in samples[key]:
            print('   DEC:', s[:120])
