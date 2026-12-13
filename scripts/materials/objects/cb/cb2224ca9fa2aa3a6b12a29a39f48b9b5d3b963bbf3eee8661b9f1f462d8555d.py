"""Map the top-level layout of CDAR entry 2087 by finding long 0xFF padding runs and
listing the section boundaries."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_b503e7148a'))
from cdarx import CDAR
c = CDAR(_ptp_config.value('input_ad5aad6768'))
blob = c.data(2087)
n = len(blob)
print('entry 2087 length', n)
runs = []
i = 0
while i < n:
    if blob[i] == 255:
        j = i
        while j < n and blob[j] == 255:
            j += 1
        if j - i >= 16:
            runs.append((i, j))
        i = j
    else:
        i += 1
print('0xFF runs (>=16 bytes):', len(runs))
for a, b in runs[:40]:
    print('   %8d..%-8d  len=%d' % (a, b, b - a))
print()
print('--- sections between padding runs (start, length, head bytes) ---')
bounds = [0] + [b for a, b in runs] + [n]
prev = 0
for a, b in runs:
    if a > prev:
        seg = blob[prev:a]
        print('  %8d  len=%-8d head=%s' % (prev, len(seg), ' '.join(('%02x' % z for z in seg[:14]))))
    prev = b
if prev < n:
    seg = blob[prev:]
    print('  %8d  len=%-8d head=%s' % (prev, len(seg), ' '.join(('%02x' % z for z in seg[:14]))))
