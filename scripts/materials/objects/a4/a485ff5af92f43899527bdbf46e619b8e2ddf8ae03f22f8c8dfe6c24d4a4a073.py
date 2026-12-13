raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
base = Path(_ptp_config.value('input_3c098855df'))
for path in [base / 'resources.assets', base / 'StreamingAssets' / 'scene' / 'scene_jp']:
    e = UnityPy.load(str(path))
    hit = []
    parsed = 0
    err = 0

    def walk(x, pre=''):
        if isinstance(x, dict):
            for k, v in x.items():
                if 'font' in k.lower() or 'outline' in k.lower() or 'fontsize' in k.lower():
                    yield (pre + k, v)
                yield from walk(v, pre + k + '.')
        elif isinstance(x, list):
            for i, v in enumerate(x):
                yield from walk(v, pre + f'[{i}].')
    for o in e.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            t = o.read_typetree()
            parsed += 1
        except Exception:
            err += 1
            continue
        vals = list(walk(t))
        if vals:
            name = t.get('m_Name')
            if not name:
                try:
                    name = o.peek_name()
                except:
                    name = ''
            hit.append((o.path_id, name, vals[:15]))
    print('\nASSET', path.name, 'parsed', parsed, 'err', err, 'hits', len(hit))
    for h in hit[:40]:
        print(h)
