raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_08590b70a6'))
from haruka_extract import decode_text
d4004 = open(_ptp_config.value('input_9b7d4c4c04'), 'rb').read()
print('=== table 4004: 32B slots ===')
n = len(d4004) // 32
slots = []
for i in range(n):
    s = d4004[i * 32:(i + 1) * 32].split(b'\x00')[0]
    slots.append(decode_text(s) if s else '')
for i, s in enumerate(slots[:64]):
    mark = ' <== 0x2f' if i == 47 else ' <== 0x2e' if i == 46 else ''
    print(f'{i:4d} (0x{i:02x}): {s!r}{mark}')
