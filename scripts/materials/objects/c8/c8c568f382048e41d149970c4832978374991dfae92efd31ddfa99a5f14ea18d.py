raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib
sys.path.insert(0, _ptp_config.value('input_05803384d1'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_b5e8bcc8ac'))
print('entries:', c.count)
for idx in (179, 2768):
    raw = c.raw(idx)
    data = zlib.decompress(raw) if raw[0] == 120 else raw
    open(f"{_ptp_config.value('input_5befd1964c')}{idx}.bin", 'wb').write(data)
    s = data.decode('utf-16-le', errors='replace')
    print(f'=== entry {idx}: {len(data)}B, {len(s)} chars')
    print('  first 80:', repr(s[:80]))
    print('  [100:180]:', repr(s[100:180]))
