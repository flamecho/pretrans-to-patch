raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_777c724ccb'))
from cdar import CDAR
sc = CDAR(_ptp_config.value('input_93e9b576f8'))
print('sub entries:', sc.count)
import collections
sizes = []
for i in range(sc.count):
    o, d, s = sc.entries[i]
    sizes.append((s, d, i))
sizes.sort(reverse=True)
print('top 15 by disk size:')
for s, d, i in sizes[:15]:
    print(f'  entry {i}: disk {s} decomp {d}')
for i in [0, 1, 2, 3, 450]:
    b = sc.data(i)
    print(f'=== entry {i}: {len(b)}B head: {b[:32].hex()}')
    s16 = b.decode('utf-16-le', errors='replace')
    print('   utf16 head:', repr(s16[:60]))
