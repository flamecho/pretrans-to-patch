raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_17d6a3f758'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_5a192bdb12'))
raw = c.raw(1155)
b = zlib.decompress(raw) if raw[0] == 120 else raw
open(_ptp_config.value('input_d6a8565fe6'), 'wb').write(b)
print('size', len(b))
print('head 64B:', b[:64].hex())
for off in range(0, 64, 4):
    print(f"{off:#06x}: {struct.unpack_from('<I', b, off)[0]:#010x}  {b[off:off + 4]}")
