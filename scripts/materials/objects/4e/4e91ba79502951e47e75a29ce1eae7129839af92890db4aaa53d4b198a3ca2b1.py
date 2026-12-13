raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_1b7914d765'), 'rb').read()
print('=== hex 0x2e80-0x2f80 ===')
print(d[11904:12160].hex())
print()
print('=== head of file structure ===')
print(d[:100].hex())
