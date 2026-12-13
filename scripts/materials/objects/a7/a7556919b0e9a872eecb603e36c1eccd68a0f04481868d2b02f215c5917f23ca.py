"""SJIS-aware scan of the script: find true structural opcodes vs 2-byte chars."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_7c02ab342b'))
from cdarx import CDAR
from collections import Counter
c = CDAR(_ptp_config.value('input_13d3f39677'))
blob = c.data(2087)
n = len(blob)
print('len', n)

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252
cnt = Counter()
i = 0
while i < n:
    x = blob[i]
    if is_lead(x) and i + 1 < n:
        i += 2
        continue
    cnt[x] += 1
    i += 1
print('single-byte (non-lead) distribution:')
for k, v in sorted(cnt.items()):
    print('  0x%02X  %d' % (k, v))
