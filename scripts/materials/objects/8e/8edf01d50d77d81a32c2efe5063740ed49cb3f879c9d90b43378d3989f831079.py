raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_72a8efbac8'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_03b9f0b4c3'))
raw = c.raw(1167)
b = zlib.decompress(raw) if raw[0] == 120 else raw
open(_ptp_config.value('input_97d377c0cb'), 'wb').write(b)
print('size', len(b))
print(b[:96].hex())
print(b[:48])
s16 = b[16:].decode('utf-16-le', errors='ignore')
print('utf16:', repr(s16[:80]))
import re
print('ascii:', re.findall(b'[ -~]{4,}', b[:2000])[:10])
