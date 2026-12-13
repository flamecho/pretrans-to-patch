raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
d = open(_ptp_config.value('input_0237bde6c8'), 'rb').read()
for k in ['シーン', 'メモリアル', '思い出']:
    b = k.encode('cp932')
    i = d.find(b)
    while i >= 0:
        print(k, hex(i), repr(d[max(0, i - 80):i + 60].decode('cp932', 'replace')))
        i = d.find(b, i + 1)
