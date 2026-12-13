raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct
sys.path.insert(0, _ptp_config.value('input_57e55f0094'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_9ff4e2a2ad'))
for name, i in [('bgm.lst', 652), ('FREAD.BIN', 1793), ('HMSGBTL1.MSG', 1135), ('defont16.bin', 2707)]:
    data = c.data(i)
    print(f'=== {name} entry {i}: {len(data)}B')
    print('head 48B:', data[:48].hex())
    row = data[32:64]
    print('row:', row.hex())
