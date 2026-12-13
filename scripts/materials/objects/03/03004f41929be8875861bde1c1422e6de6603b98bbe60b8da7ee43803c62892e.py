raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re, sys, os
p = _ptp_config.value('input_9890a06345')
d = open(p, 'rb').read()
for pat in ['.mes', '.MES', '【', '】', '.TITLE', '.SELECT', '.JUMP', 'name', 'NAME', 'Name']:
    b = pat.encode('cp932')
    idx = [m.start() for m in re.finditer(re.escape(b), d)]
    print(repr(pat), len(idx), [hex(i) for i in idx[:6]])
