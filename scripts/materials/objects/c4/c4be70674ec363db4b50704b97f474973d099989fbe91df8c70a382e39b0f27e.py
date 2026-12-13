raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, collections, zlib
sys.path.insert(0, _ptp_config.value('input_bdc7fb3a10'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_1994080ec7'))
raw = c.raw(2512)
blob = zlib.decompress(raw) if raw[0] == 120 else raw
print('script size', len(blob))
ids = collections.Counter()
i = 0
n = len(blob)
while i < n - 3:
    if blob[i] == 37:
        ids[blob[i + 1] | blob[i + 2] << 8] += 1
        i += 3
    else:
        i += 1
print('distinct ids:', len(ids), 'total refs:', sum(ids.values()))
print('max id:', max(ids))
print('top 25:', [(hex(k), v) for k, v in ids.most_common(25)])
print('ids over 1000:', sum((1 for k in ids if k > 1000)), 'ids over 2000:', sum((1 for k in ids if k > 2000)))
