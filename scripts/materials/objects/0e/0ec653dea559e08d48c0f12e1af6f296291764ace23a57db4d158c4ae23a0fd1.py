raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_ce875794a8'), 'rb').read()
i = 0
while True:
    i = d.find(b'TRAP', i)
    if i < 0:
        break
    print(f'TRAP @{i:#08x}: next 24B: {d[i + 4:i + 28].hex()}')
    i += 1
