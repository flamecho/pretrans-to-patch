raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
for p in [_ptp_config.value('input_1874d6e195'), _ptp_config.value('input_183bf100b7')]:
    d = open(p, 'rb').read()
    print('=====', p)
    for m in re.finditer(b'\\.TITLE[^\\r]*', d):
        print(hex(m.start()), m.group().decode('cp932', 'replace'))
