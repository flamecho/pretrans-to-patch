raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
d = open(_ptp_config.value('input_f548c372e8'), 'rb').read()
s = set(re.findall(b'[ -~]{4,}', d))
print('=== ASCII strings in ar920 ===')
for x in sorted(s):
    print(x.decode('ascii', 'replace'))
print('=== hex 0x120..0x200 ===')
print(d[288:512].hex())
