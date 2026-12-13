raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, zlib, struct
sys.path.insert(0, _ptp_config.value('input_bab34000e1'))
from cdar import CDAR
c = CDAR(_ptp_config.value('input_2db8c4f49c'))
raw = c.raw(701)
data = zlib.decompress(raw) if raw[0] == 120 else raw
open(_ptp_config.value('input_43b0783ad9'), 'wb').write(data)
print('nested CDAR size:', len(data))
print('magic:', data[:4], 'unk:', struct.unpack_from('<I', data, 4)[0], 'count:', struct.unpack_from('<I', data, 8)[0])
cc = CDAR.__new__(CDAR)
import inspect
print(inspect.signature(CDAR.__init__))
