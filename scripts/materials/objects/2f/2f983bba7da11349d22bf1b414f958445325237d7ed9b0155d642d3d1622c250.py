raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_5d89c96809'), 'rb').read()
n = len(d) // 2
vv = struct.unpack_from('<%dH' % n, d, 0)
print('u16 count:', n, '/4 =', n / 4)
for g in range(16):
    quad = vv[g * 4:g * 4 + 4]
    print(f'g{g}: {[hex(x) for x in quad]}')
print('as pairs:')
for g in range(10):
    print(f'  p{g}: {[hex(x) for x in vv[g * 2:g * 2 + 2]]}')
