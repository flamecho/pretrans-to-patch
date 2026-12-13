raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
b = open(_ptp_config.value('input_a427fbb6f8'), 'rb').read()
print('=== u32 view 0x40..0xC0')
for off in range(64, 192, 4):
    print(f"{off:#06x}: {struct.unpack_from('<I', b, off)[0]:#010x}")
print('=== u16 view 0x40..0xC0')
for off in range(64, 192, 2):
    print(f"{off:#06x}: {struct.unpack_from('<H', b, off)[0]:#06x}")
