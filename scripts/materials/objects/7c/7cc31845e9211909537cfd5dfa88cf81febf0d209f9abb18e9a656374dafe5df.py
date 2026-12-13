raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_6456d2a384'))
from cpk import CPK
cpk = CPK(_ptp_config.value('input_bb3f9dc343'))
print('entries:', len(cpk.entries))
exts = {}
for e in cpk.entries:
    n = e.get('name') or '(none)'
    ext = n.split('.')[-1].lower() if '.' in n else '(none)'
    exts[ext] = exts.get(ext, 0) + 1
print('exts:', dict(sorted(exts.items(), key=lambda x: -x[1])))
cpk.extract_all(_ptp_config.value('input_68ca149c81'))
print('done')
