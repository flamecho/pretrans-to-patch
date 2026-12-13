raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_3cada1a2a0'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b489a5a5f1'))
raw = c.raw(1544)
data = zlib.decompress(raw) if raw[0] == 120 else raw
cnt = struct.unpack_from('<I', data, 8)[0]
ent_off = 16 + 4 * cnt + 15 & ~15
print('count', cnt)
for i in range(cnt):
    o, ds, s = struct.unpack_from('<III', data, ent_off + 12 * i)
    b = data[o:o + s]
    if b[:1] == b'x':
        try:
            b = zlib.decompress(b)
        except:
            pass
    print(f'sub{i}: {len(b)}B head {b[:24].hex()}')
    if i == 1:
        open(_ptp_config.value('input_24b2a37ca0'), 'wb').write(b)
        for off in range(0, 96, 4):
            print(f"   {off:#06x}: {struct.unpack_from('<I', b, off)[0]:#010x}")
