raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_b0622cda35'), 'rb').read()
print('=== 0x7390..0x7480:')
seg = d[29584:29824]
print(seg.hex())
for i in range(29440, 29744):
    if d[i] == 198:
        print(f'c6 at {i:#x}: ctx {d[i - 12:i + 12].hex()}')
