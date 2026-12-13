raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_bb7d34d2f5'), 'rb').read()
for off in (11860, 12544, 20480, 32768, 49152, 69632):
    print(f'=== @{off:#x}:')
    print(d[off:off + 96].hex())
