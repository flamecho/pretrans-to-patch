raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, collections
sys.path.insert(0, _ptp_config.value('input_d1a241ccb6'))
from cpk import CPK
for cp in ['umd1.cpk', 'umd2.cpk']:
    c = CPK(cp)
    names = [e['name'] for e in c.entries if e.get('name')]
    print('===', cp, len(names))
    cnt = collections.Counter((n.split('/')[0] for n in names))
    for k, v in sorted(cnt.items()):
        print('  %-24s %d' % (k, v))
    ext = collections.Counter((n.rsplit('.', 1)[-1] if '.' in n.split('/')[-1] else '(none)' for n in names))
    print('  ext:', dict(ext))
