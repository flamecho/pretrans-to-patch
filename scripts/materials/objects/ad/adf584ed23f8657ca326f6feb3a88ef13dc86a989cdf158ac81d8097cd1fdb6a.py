raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_6fc0c8d0ad'), 'rb').read()
cnt = struct.unpack_from('<I', d, 8)[0]
ent_off = 16 + 4 * cnt + 15 & ~15
print('count', cnt, 'ent_off', hex(ent_off))
for i in list(range(6)) + [99, 100, 101, 899, 900, 901, 902]:
    row = d[ent_off + 12 * i:ent_off + 12 * i + 12]
    print(f"e{i:3d}: {row.hex()}  = {struct.unpack('<III', row)}")
print('hashes[0:8]:', [hex(x) for x in struct.unpack_from('<8I', d, 16)])
t = open(_ptp_config.value('input_77ffa6ac5b'), 'rb').read()
print('top DATA.BIN size', len(t))
c2 = struct.unpack_from('<I', t, 8)[0]
eo = 16 + 4 * c2 + 15 & ~15
for i in [0, 1, 2, 2836]:
    row = t[eo + 12 * i:eo + 12 * i + 12]
    print(f"top e{i}: {struct.unpack('<III', row)}")
