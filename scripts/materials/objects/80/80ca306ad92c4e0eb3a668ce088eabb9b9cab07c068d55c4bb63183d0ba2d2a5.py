raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import glob
files = sorted(glob.glob(_ptp_config.value('input_dbcc66b4b3')))
d = open(_ptp_config.value('input_afcfcac746'), 'rb').read()
i = 0
n = 0
while True:
    i = d.find(b'\x81$', i + 1)
    if i < 0 or n >= 6:
        break
    print(f'--- 8124 at {i:#06x}, prev 24B: {d[max(0, i - 24):i].hex()}')
    print(f'    next 48B: {d[i:i + 48].hex()}')
    n += 1
