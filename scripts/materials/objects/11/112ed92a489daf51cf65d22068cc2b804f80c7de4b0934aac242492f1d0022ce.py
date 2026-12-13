raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os
sys.path.insert(0, _ptp_config.value('input_6e6c9002a3'))
from cpk import CPK
import glob
for pat in ['ev048_0043', 'ev010_0001', 'ev000_0001']:
    p = f"{_ptp_config.value('input_c0c554901f')}{pat}.cpk"
    if not os.path.exists(p):
        print('missing', p)
        continue
    out = f"{_ptp_config.value('input_37077a0733')}{pat}"
    cpk = CPK(p)
    names = [e.get('name') for e in cpk.entries]
    print('===', pat, 'entries', len(cpk.entries), names[:20])
    cpk.extract_all(out)
