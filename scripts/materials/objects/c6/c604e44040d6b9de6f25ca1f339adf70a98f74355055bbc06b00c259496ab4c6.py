raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib
d = open(_ptp_config.value('input_3bdf42b3b3'), 'rb').read()
for off in (19684, 16928, 11536, 25152, 35840, 3072, 66752, 36436):
    print(f'{off:#x}: {d[off:off + 16].hex()}')
cnt = struct.unpack_from('<I', d, 8)[0]
ent_off = 16 + 4 * cnt + 15 & ~15
print('--- 8-byte rows ---')
okc = 0
sizes = []
for i in range(cnt):
    o, s = struct.unpack_from('<II', d, ent_off + 8 * i)
    ok = o + s <= len(d)
    if ok:
        okc += 1
    sizes.append((o, s, i))
print('in-bounds rows:', okc, '/', cnt)
for o, s, i in sizes[:6]:
    print(f'e{i}: off={o:#x} size={s}')
for o, s, i in sizes[:4]:
    b = d[o:o + 8]
    print(f'e{i} bytes@off: {b.hex()}', 'zlib!' if b[0] == 120 else '')
