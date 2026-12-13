raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_820bfe1c63'), 'rb').read()
base = 448448
cnt = struct.unpack_from('<I', d, base + 4)[0]
print('e1 strings:', cnt)
strs = []
for i in range(cnt):
    a = struct.unpack_from('<I', d, base + 8 + i * 4)[0]
    b = struct.unpack_from('<I', d, base + 8 + i * 4 + 4)[0] if i + 1 < cnt else 0
    seg = d[base + a:base + b] if b > a else d[base + a:base + a + 64]
    seg = seg.split(b'\x00')[0] if b'\x00' in seg[:4] else seg
    strs.append(seg)
for i, s in enumerate(strs[:60]):
    pairs = [s[j:j + 2].hex() for j in range(0, len(s) - 1, 2)]
    print(f"{i:3d} len={len(s):3d}: {' '.join(pairs)}")
