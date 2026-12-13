raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, collections
sys.path.insert(0, _ptp_config.value('input_a4ca4d71c3'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_e26329a68e'))
blob = c.data(2512)
print('script size', len(blob))
open(_ptp_config.value('input_3392bf83cf'), 'wb').write(blob)
cnt = collections.Counter()
i = 0
n = len(blob)
while i < n - 2:
    if blob[i] == 37:
        vid = blob[i + 1] | blob[i + 2] << 8
        cnt[vid] += 1
        i += 3
    else:
        i += 1
print('distinct ids', len(cnt), 'max', max(cnt) if cnt else None, 'min', min(cnt) if cnt else None)
print('total occurrences', sum(cnt.values()))
print('top', cnt.most_common(25))
ids = sorted(cnt)
print('id range sample: ', ids[:40])
print('coverage: ids<0x100:', sum((v for k, v in cnt.items() if k < 256)), ' <0x400:', sum((v for k, v in cnt.items() if k < 1024)), ' <0x800:', sum((v for k, v in cnt.items() if k < 2048)), ' <0x1000:', sum((v for k, v in cnt.items() if k < 4096)))
