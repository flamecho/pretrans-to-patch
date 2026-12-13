raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_8c94109c2a'), 'rb').read()
base = 446592
g = d[base:448448]
cnt = struct.unpack_from('<I', g, 4)[0]
print('gap1 MARC count', cnt)
ents = []
o = 8
for i in range(cnt):
    a = struct.unpack_from('<I', g, o)[0]
    b = struct.unpack_from('<I', g, o + 4)[0]
    ents.append((a, b))
    o += 8
for i, (a, b) in enumerate(ents):
    sz = b - a
    head = g[a:a + 24] if 0 <= a < len(g) else b''
    print(f's{i:2d}: off={a:#06x} end={b:#06x} size={sz} head={head[:16].hex()}')
    print('      ascii:', ''.join((chr(x) if 32 <= x < 127 else '.' for x in head[:16])))
