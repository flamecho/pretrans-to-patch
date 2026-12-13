raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_660358c07f'))
from haruka_extract import decode_text
t = open(_ptp_config.value('input_ad46f0fe70'), 'rb').read()
start = 50055
recs = []
off = start
while off + 16 <= len(t):
    b = t[off:off + 16].split(b'\x00')[0]
    recs.append(decode_text(b) if b and b[0] & 128 else None)
    off += 16
for base in (168, 192, 240, 96, 120, 144):
    print(f'=== recs[{base}..{base + 26}]:')
    print(' ', [r for r in recs[base:base + 26]])
