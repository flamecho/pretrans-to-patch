"""Search the script for suspicious SJIS pairs (repurposed slots) and list following bytes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle
sys.path.insert(0, _ptp_config.value('input_6b8875cb5f'))
sys.path.insert(0, _ptp_config.value('input_454749614b'))
from cdarx import CDAR
import emit_v3 as E
from collections import Counter, defaultdict
c = CDAR(_ptp_config.value('input_e0ff0e56a6'))
d = c.data(2087)
print('script len', len(d))
TARGETS = {'81 90 ($)': bytes([129, 144]), '81 91 (c)': bytes([129, 145]), '81 92 (pound)': bytes([129, 146]), '84 83 (cyr es)': bytes([132, 131]), '81 5c (dash)': bytes([129, 92]), '81 5b (brace)': bytes([129, 91])}
for name, pair in TARGETS.items():
    n = d.count(pair)
    print('%-16s count=%d' % (name, n))
print()
print('=== context of 84 83 (all) ===')
i = 0
k = 0
while True:
    j = d.find(bytes([132, 131]), i)
    if j < 0 or k >= 60:
        break
    seg = d[max(0, j - 8):j + 14]
    ann = []
    m = 0
    n = len(seg)
    while m < n:
        x = seg[m]
        if E.is_lead(x) and m + 1 < n:
            try:
                ch = seg[m:m + 2].decode('cp932')
                ann.append(ch)
                m += 2
                continue
            except Exception:
                pass
        if x == 126 and m + 1 < n:
            ann.append('§%02x' % seg[m + 1])
            m += 2
            continue
        if x in E.TABLE and E.TABLE[x]:
            ann.append(E.TABLE[x])
            m += 1
            continue
        if x in E.SPECIAL:
            ann.append(E.SPECIAL[x])
            m += 1
            continue
        ann.append('[%02x]' % x)
        m += 1
    print('  @%-7d raw=%s  -> %s' % (j, ' '.join(('%02x' % y for y in seg)), ''.join(ann)))
    i = j + 1
    k += 1
print('total 84 83:', k)
