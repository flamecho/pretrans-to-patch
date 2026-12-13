"""Dump candidate name/var entries."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_35d418ce16'))
sys.path.insert(0, _ptp_config.value('input_5edce07a4d'))
from cdarx import CDAR
import emit_final as E
c = CDAR(_ptp_config.value('input_7074a4f2f5'))
for i in [230, 263, 346, 481, 554, 701, 899, 960, 1085, 1100, 1105, 1111, 1109]:
    if i >= c.count:
        print('entry %d missing' % i)
        continue
    d = c.data(i)
    print('===== entry %d  len=%d  head=%s =====' % (i, len(d), d[:16].hex()))
    s = E.decode(d)[0]
    print(repr(s[:400]))
    print()
