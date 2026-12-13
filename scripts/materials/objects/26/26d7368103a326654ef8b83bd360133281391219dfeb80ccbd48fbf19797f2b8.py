raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, collections
sys.path.insert(0, _ptp_config.value('input_9aabde6156'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_50b29f4ac9'))
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if data[:4] != b'CDAR':
        continue
    cnt = struct.unpack_from('<I', data, 8)[0]
    print(f'entry {i}: nested CDAR size {len(data)} count {cnt}')
