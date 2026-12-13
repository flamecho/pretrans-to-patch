raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_9ea31d5b29'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_708d95c9d6'))
raw = c.raw(1544)
data = zlib.decompress(raw) if raw[0] == 120 else raw
cnt = struct.unpack_from('<I', data, 8)[0]
ent_off = 16 + 4 * cnt + 15 & ~15
o, ds, s = struct.unpack_from('<III', data, ent_off + 12 * 9)
b = data[o:o + s]
if b[:1] == b'x':
    b = zlib.decompress(b)
open(_ptp_config.value('input_142a6700ad'), 'wb').write(b)
print('size', len(b))
print('=== first 600B as latin:')
print(b[:600].decode('latin1'))
print()
print('=== utf16 test:', b[:60].decode('utf-16-le', errors='replace')[:30])
