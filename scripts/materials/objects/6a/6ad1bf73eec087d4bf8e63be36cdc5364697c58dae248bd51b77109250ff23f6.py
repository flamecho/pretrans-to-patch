raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib
d = open(_ptp_config.value('input_3dead118ce'), 'rb').read()
print('file size:', len(d))
cnt = struct.unpack_from('<I', d, 8)[0]
print('count:', cnt)
ent_off = 16 + 4 * cnt + 15 & ~15
print('entry table @', hex(ent_off))

def show(i):
    o, ds, s = struct.unpack_from('<III', d, ent_off + 12 * i)
    ok = o + s <= len(d)
    print(f'e{i}: off={o:#x} decomp={ds} size={s} inbounds={ok}')
for i in list(range(4)) + [100, 400, 700, 870, 880, 890, 895, 898, 900, 901, 902]:
    show(i)
print('unk2:', struct.unpack_from('<I', d, 12)[0])
