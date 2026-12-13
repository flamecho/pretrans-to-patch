raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os
sys.path.insert(0, _ptp_config.value('input_756ca37a16'))
from cpk import CPK
SKIP = {'anime_enemy', 'texture', 'movie', 'sound', 'npc', 'town', 'icon'}
for cp, out in [('umd1.cpk', 'out1'), ('umd2.cpk', 'out2')]:
    c = CPK(cp)
    n = 0
    for e in c.entries:
        nm = e.get('name') or ''
        if not nm:
            continue
        if nm.split('/')[0] in SKIP:
            continue
        d = os.path.join(out, *nm.split('/'))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        with open(d, 'wb') as o:
            o.write(c.raw(e))
        n += 1
    print(cp, '->', out, n)
