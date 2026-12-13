raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import struct
p = Path(_ptp_config.value('input_5baa2b3f35'))
d = p.read_bytes()
n = struct.unpack_from('<I', d)[0]
for i in (6337, 1822, 4461):
    r = d[4 + i * 28:4 + (i + 1) * 28]
    k = struct.unpack_from('<I', r)[0]
    raw = k.to_bytes(4, 'big').rstrip(b'\x00')
    print(i, k, k.to_bytes(4, 'big').hex(), raw, raw.decode('utf8'), struct.unpack_from('<IIHH4f', r))
