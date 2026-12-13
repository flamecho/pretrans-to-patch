raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_d51c382031'), 'rb').read()
import re
n = 0
for m in re.finditer(b'\\x81\\xfc', d):
    i = m.start()
    ctx = d[max(0, i - 60):i + 40]
    n += 1
    if n <= 10:
        print(f'@{i:#x}:', d[max(0, i - 24):i + 24].hex())
        print('   ', d[max(0, i - 24):i + 24].decode('cp932', errors='replace'))
print('total 81fc:', n)
