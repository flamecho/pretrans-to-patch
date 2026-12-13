raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_ac49cc3bc1'), 'rb').read()
for val in (196, 197, 198, 199, 200, 201, 202, 203):
    pat = bytes([4, 3, 4, val])
    i = d.find(pat)
    print(f'=== lit[{val}] ref @{i:#x}')
    lo = max(0, i - 40)
    hi = i + 40
    print('   ', d[lo:hi].hex())
