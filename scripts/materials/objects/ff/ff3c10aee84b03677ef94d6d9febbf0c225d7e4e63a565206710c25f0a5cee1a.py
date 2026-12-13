raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_e84dbfd32a'))
from cpk import CPK
cpk = CPK(_ptp_config.value('input_37eaf536c2'))
exts = {}
evb = []
for e in cpk.entries:
    n = e.get('name') or ''
    if n.endswith('.evb'):
        evb.append(e)
    ext = n.split('.')[-1] if '.' in n else '(none)'
    exts[ext] = exts.get(ext, 0) + 1
print('total', len(cpk.entries))
print('exts', exts)
print('evb count', len(evb))
print('first 5 evb:', [e['name'] for e in evb[:5]])
print('last 5 evb:', [e['name'] for e in evb[-5:]])
evb_sorted = sorted(evb, key=lambda e: -e['FileSize'])
print('biggest evb:', [(e['name'], e['FileSize']) for e in evb_sorted[:5]])
