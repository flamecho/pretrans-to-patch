raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_3e9053b062'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_f435f69a70'))
b = None
for i in range(c.count):
    raw = c.raw(i)
    if len(raw) < 16:
        continue
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    if data[:8] == b'XF1G5200' and len(data) == 76872:
        b = data
        idx = i
        break
print('found entry', idx, len(b))
open(_ptp_config.value('input_da4381ce96'), 'wb').write(b)
s = b[8:].decode('utf-16-le', errors='ignore')
import re
regions = []
for m in re.finditer('[\\u4e00-\\u9fff\\ue040-\\ueaa4][\\u4e00-\\u9fff\\ue040-\\ueaa4\\u3000-\\u3001\\u3002\\uff01\\uff1f]{2,}', s):
    regions.append((m.start(), m.group()))
print('clusters:', len(regions))
for st, g in regions[:15]:
    print(f'@{st * 2 + 8:#x}(byte): {g!r}')
