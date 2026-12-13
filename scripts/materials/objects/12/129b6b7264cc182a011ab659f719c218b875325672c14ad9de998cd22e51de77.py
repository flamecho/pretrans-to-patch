raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct, collections
sys.path.insert(0, _ptp_config.value('input_ef2ef0ea32'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_7f2486a86c'))
gt = []
for i in range(c.count):
    try:
        raw = c.raw(i)
        if len(raw) < 16:
            continue
        data = zlib.decompress(raw) if raw[0] == 120 else raw
    except Exception:
        continue
    if data[:4] == b'GT1G':
        gt.append((i, data))
print('GT1G:', len(gt))
i, b = gt[0]
open(_ptp_config.value('input_63fe61302f'), 'wb').write(b)
print(f'entry {i}: {len(b)}B')
for off in range(0, 128, 4):
    u = struct.unpack_from('<I', b, off)[0]
    print(f'{off:#06x}: {u:#010x} {b[off:off + 4]}')
