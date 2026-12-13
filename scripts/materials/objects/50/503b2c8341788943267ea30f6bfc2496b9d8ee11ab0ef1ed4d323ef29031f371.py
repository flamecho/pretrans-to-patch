"""Collect standalone structural bytes (0x76/0x77/0x7c) and their argument shapes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_803b67bd91'))
from cdarx import CDAR
from collections import Counter
c = CDAR(_ptp_config.value('input_5612dc95e6'))
blob = c.data(2087)
n = len(blob)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
seq = []
i = 0
while i < n:
    x = blob[i]
    if is_lead(x):
        i += 2
        continue
    seq.append(i)
    i += 1
cnt76 = Counter()
cnt77 = Counter()
cnt7c = Counter()
prev76 = Counter()
for k, p in enumerate(seq):
    x = blob[p]
    nxt = blob[p + 1:p + 7].hex()
    if x == 118:
        cnt76[blob[p + 1:p + 3].hex()] += 1
    elif x == 119:
        cnt77[blob[p + 1:p + 3].hex()] += 1
    elif x == 124:
        cnt7c[blob[p + 3:p + 4].hex()] += 1
print('standalone 0x76:', sum(cnt76.values()))
print('  arg2 distribution (top 15):', cnt76.most_common(15))
print('standalone 0x77:', sum(cnt77.values()))
print('  arg2 distribution (top 15):', cnt77.most_common(15))
print('standalone 0x7c:', sum(cnt7c.values()))
print('  byte after msgid (top 15):', cnt7c.most_common(15))
