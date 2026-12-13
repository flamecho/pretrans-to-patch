"""Scan all CDAR entries; report size / zero-ratio / entropy / 32-byte-row structure
to locate a font atlas."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import math
import sys
import collections
sys.path.insert(0, _ptp_config.value('input_742878aa1b'))
from cdar2 import CDAR
a = CDAR('DATA.BIN')
rows = []
for i in range(a.count):
    try:
        blob = a.data(i)
    except Exception:
        continue
    n = len(blob)
    if n < 20000:
        continue
    z = blob.count(0) / n
    f7 = blob.count(127) / n
    ff = blob.count(255) / n
    cnt = collections.Counter(blob)
    ent = -sum((c / n * math.log2(c / n) for c in cnt.values()))
    rows.append((n, i, z, f7, ff, ent, n % 32, n % 128))
rows.sort(reverse=True)
print('%-6s %-10s %-6s %-6s %-6s %-6s %-4s %-4s' % ('idx', 'size', 'zero', '7f', 'ff', 'ent', '%32', '%128'))
for n, i, z, f7, ff, ent, m32, m128 in rows[:70]:
    print('%-6d %-10d %-6.3f %-6.3f %-6.3f %-6.3f %-4d %-4d' % (i, n, z, f7, ff, ent, m32, m128))
print('total large entries', len(rows))
