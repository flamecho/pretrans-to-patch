raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_e33a629a30'), 'rb').read()
for p in range(30808, 30896, 8):
    arg1 = struct.unpack_from('<I', d, p)[0]
    op = d[p + 4]
    a0 = d[p + 5]
    a2 = d[p + 6]
    a3 = d[p + 7]
    print(f'{p:#08x} arg1={arg1:<6} op={op:#04x} a0={a0} a2={a2} a3={a3}')
