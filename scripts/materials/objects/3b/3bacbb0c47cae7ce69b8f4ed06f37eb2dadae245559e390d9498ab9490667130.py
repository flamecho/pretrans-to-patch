raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_b081c77ed5'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_9e84320fac'))
for idx in (4418, 5740, 868):
    d = c.data(idx)
    open(f"{_ptp_config.value('input_c6dc634b07')}{idx}.bin", 'wb').write(d)
    print('=== entry', idx, len(d))
    print('head hex:', d[:96].hex(' '))
    parts = d.split(b'\x00')
    print('parts', len(parts), 'nonempty', sum((1 for p in parts if p)))
    print('first 40 parts:', [p[:24] for p in parts[:40]])
