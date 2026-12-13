"""Dump every occurrence of the suspicious "repurposed font slot" pairs
(0x8190 / 0x8191 / 0x8192) and the standard ？/！ (0x8148 / 0x8149), with context."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
from collections import Counter
sys.path.insert(0, _ptp_config.value('input_6d832519c8'))
import emit_v7 as E
msgs = pickle.load(open(E.SRC, 'rb'))
PAIRS = {33168: '?', 33169: '?', 33170: '?', 33096: '?', 33097: '!'}
LIM = int(sys.argv[1]) if len(sys.argv) > 1 else 6

def render(b, mark_hi, mark_lo):
    """decode but show the marked pair as 【XX】"""
    out = []
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if E.is_lead(x) and m + 1 < n:
            pair = b[m:m + 2]
            if x == mark_hi and pair[1] == mark_lo:
                out.append('【%02X%02X】' % (x, pair[1]))
                m += 2
                continue
            try:
                out.append(pair.decode('cp932'))
                m += 2
                continue
            except Exception:
                pass
            m += 2
            continue
        if x == 126 and m + 1 < n:
            out.append('〔var〕')
            m += 2
            continue
        s = E.SPECIAL.get(x) or E.MACRO.get(x) or (E.TABLE.get(x) if x in E.TABLE else None)
        if x in E.DROP1:
            out.append('')
            m += 1
            continue
        if s:
            out.append(s)
            m += 1
            continue
        out.append('{%02x}' % x)
        m += 1
    return ''.join(out)
cnt = Counter()
for mid, b in msgs:
    if mid in E.NONDIALOG:
        continue
    m = 0
    n = len(b)
    while m < n:
        x = b[m]
        if x == 126 and m + 1 < n:
            m += 2
            continue
        if E.is_lead(x) and m + 1 < n:
            key = x << 8 | b[m + 1]
            if key in PAIRS:
                cnt[key] += 1
            m += 2
            continue
        m += 1
print('frequency:', {'%04X' % k: v for k, v in sorted(cnt.items())})
print()
for key in sorted(PAIRS):
    hi, lo = (key >> 8, key & 255)
    print('================ 0x%04X (%d) ================' % (key, cnt.get(key, 0)))
    k = 0
    for mid, b in msgs:
        if mid in E.NONDIALOG:
            continue
        if bytes([hi, lo]) not in b:
            continue
        print('   mid=%-6d %s' % (mid, render(b, hi, lo)[:88]))
        k += 1
        if k >= LIM:
            break
    print()
