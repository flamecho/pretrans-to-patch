raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import struct
p = Path(_ptp_config.value('input_1f63f867f5'))
d = p.read_bytes()
for i in range(10):
    r = d[4 + i * 28:4 + (i + 1) * 28]
    print(i, r[:16].hex(), struct.unpack_from('<I', r)[0], struct.unpack_from('>I', r)[0])
