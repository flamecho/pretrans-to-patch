raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_b2d1638b3b'), 'rb').read()
base = 448448
cnt = struct.unpack_from('<I', d, base + 4)[0]
print('nested MARC count', cnt)
offs = [struct.unpack_from('<I', d, base + 8 + 4 * i)[0] for i in range(cnt)]
print('first 8 offs:', [hex(x) for x in offs[:8]])
print('last 4 offs:', [hex(x) for x in offs[-4:]])
a0 = base + offs[0]
print('data at first off (abs', hex(a0), '):')
for i in range(6):
    rec = d[a0 + 16 * i:a0 + 16 * i + 16]
    print(' ', rec.hex())
for i in range(6):
    vals = struct.unpack_from('<5I', d, a0 + 16 * i)
    print('  u32x5:', [hex(v) for v in vals])
print('after table:', d[a0 + 16 * 151:a0 + 16 * 151 + 32].hex())
