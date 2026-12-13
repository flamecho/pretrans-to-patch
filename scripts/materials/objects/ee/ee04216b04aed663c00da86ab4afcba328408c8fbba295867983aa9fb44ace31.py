raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
base = Path(_ptp_config.value('input_6f9f1f91e7'))
for p in [base / 'resources.assets', base / 'StreamingAssets' / 'font' / 'font_jp', base / 'StreamingAssets' / 'scene' / 'scene_jp', base / 'StreamingAssets' / 'scenario' / 'scenario01']:
    print('\nFILE', p.name)
    try:
        env = UnityPy.load(str(p))
    except Exception as e:
        print('load err', e)
        continue
    counts = {}
    matches = []
    for o in env.objects:
        t = o.type.name
        counts[t] = counts.get(t, 0) + 1
        if t in ('MonoBehaviour', 'Font', 'TextAsset', 'Texture2D', 'Material'):
            try:
                n = o.peek_name() or ''
            except Exception:
                n = ''
            if any((x in n.lower() for x in ('tsuku', 'chiaro', 'font', 'serif', 'mincho', 'sans', 'fancy'))):
                matches.append((o.path_id, t, n))
    print('counts', counts)
    print('matches', matches)
