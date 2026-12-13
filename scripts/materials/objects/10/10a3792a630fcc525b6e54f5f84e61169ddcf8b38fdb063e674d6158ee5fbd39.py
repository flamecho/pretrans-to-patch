raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
d = open(_ptp_config.value('input_35bb81c1b8'), 'rb').read()
print('size', len(d))
cnt = struct.unpack_from('<I', d, 4)[0]
print('MARC count', cnt)
entries = []
o = 8
for i in range(cnt):
    off = struct.unpack_from('<I', d, o)[0]
    end = struct.unpack_from('<I', d, o + 4)[0]
    entries.append((off, end))
    o += 8
for i, (a, b) in enumerate(entries):
    sz = b - a
    head = d[a:a + 16]
    magic = ''.join((chr(x) if 32 <= x < 127 else '.' for x in head[:4]))
    print(f'e{i:2d}: off={a:#08x} end={b:#08x} size={sz:#x}({sz}) head={head[:8].hex()} [{magic}]')
