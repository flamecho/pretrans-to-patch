raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_4f22f8d188'), 'rb').read()
base = 448448
cnt = struct.unpack_from('<I', d, base + 4)[0]
for i in range(25):
    a = struct.unpack_from('<I', d, base + 8 + i * 4)[0]
    b = struct.unpack_from('<I', d, base + 8 + i * 4 + 4)[0] if i + 1 < cnt else a + 32
    seg = d[base + a:base + b].split(b'\x00')[0]
    if not seg:
        continue
    try:
        s = seg.decode('cp932')
        print(f'{i:3d}: {s!r}')
    except Exception as e:
        print(f'{i:3d}: ERR {e} | {seg[:16].hex()}')
