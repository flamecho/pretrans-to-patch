raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_76d345ed5a'), 'rb').read()
print('len', len(d))
import re
for m in re.finditer(b'MPB\\x00|MPB', d):
    print('MPB at', hex(m.start()), 'ctx', d[max(0, m.start() - 8):m.start() + 8])
