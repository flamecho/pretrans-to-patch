raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
p = _ptp_config.value('input_27cb29b129')
d = open(p, 'rb').read()
seg = d[75088:75648]
print(seg.decode('cp932', 'replace'))
print('======= 0x199c0')
print(d[104832:105024].decode('cp932', 'replace'))
print('======= 0x102e00')
print(d[1060336:1060480].decode('cp932', 'replace'))
