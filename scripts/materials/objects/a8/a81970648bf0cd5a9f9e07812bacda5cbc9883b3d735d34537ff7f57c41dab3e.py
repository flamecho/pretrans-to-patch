raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_846dfb1312'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b88977a3e6'))
print('entries:', c.count)
raw = c.raw(2512)
b = raw
try:
    b = zlib.decompress(raw)
except Exception:
    pass
print('entry 2512:', len(b), 'head:', b[:32].hex())
open(_ptp_config.value('input_15850368c2'), 'wb').write(b)
k = '仕方がない'.encode('cp932')
i = b.find(k)
print('仕方がない @', hex(i) if i >= 0 else 'NOT FOUND')
if i >= 0:
    lo = max(0, i - 80)
    hi = min(len(b), i + 120)
    print('ctx hex:', b[lo:hi].hex())
    print('ctx sjis:', b[lo:hi].decode('cp932', errors='replace'))
