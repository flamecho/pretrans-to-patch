"""Distribution of the '07 XX' instruction (SJIS-aware)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_f30b0963f1'))
from cdarx import CDAR
from collections import Counter
c = CDAR(_ptp_config.value('input_5315d149b7'))
blob = c.data(2087)
n = len(blob)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
cnt2 = Counter()
i = 0
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    if x == 7:
        cnt2['%02x %02x' % (blob[i + 1], blob[i + 2]) if i + 2 < n else '??'] += 1
        i += 1
        continue
    i += 1
print('07 XX distribution (top 30):')
for k, v in cnt2.most_common(30):
    print('  07 %s   %d' % (k, v))
print('total 07 occurrences:', sum(cnt2.values()))
