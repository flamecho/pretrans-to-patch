raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root = Path(_ptp_config.value('input_740eaeef85'))
files = [p for p in root.iterdir() if p.is_file() and (not p.name.endswith('.resS'))]
for p in files:
    try:
        env = UnityPy.load(str(p))
        hits = []
        for o in env.objects:
            n = o.peek_name() or ''
            if o.type.name == 'MonoBehaviour' and ('SDF' in n or 'Font' in n or 'font' in n) or o.type.name == 'Font':
                hits.append((o.type.name, o.path_id, n))
        if hits:
            print(p.name, '::', ' | '.join((f'{typ}#{pid}:{name}' for typ, pid, name in hits)))
    except Exception as e:
        pass
