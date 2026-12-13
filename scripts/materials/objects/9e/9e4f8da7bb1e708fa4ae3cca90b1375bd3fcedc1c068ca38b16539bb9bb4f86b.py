raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_9f7612e4b4'))
from cpk import CPK
for cp in ['umd1.cpk', 'umd2.cpk']:
    c = CPK(cp)
    print('==============', cp)
    for e in c.entries:
        n = e.get('name') or ''
        if n.split('/')[0] in ('anime_enemy', 'texture', 'movie', 'sound'):
            continue
        print('%-52s %10d %10d' % (n, e.get('FileSize', 0), e.get('ExtractSize', 0)))
