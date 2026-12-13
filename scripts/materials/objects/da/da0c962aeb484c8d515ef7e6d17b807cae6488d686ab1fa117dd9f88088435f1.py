raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import UnityPy
import struct
import json
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_57e7bae997')
env = UnityPy.load(str(w / 'resources/Data/resources.assets'))
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    raw = o.get_raw_data()
    if b'g_name' not in raw:
        continue
    at = raw.index(b'g_name')
    print('CONFIG', o.path_id, len(raw), 'HEAD', raw[:80].hex(), 'EXCERPT', at, raw[max(0, at - 12):at + 100].hex())
    try:
        d = o.read_typetree()
        print('TREE', d.get('m_Name'), list(d))
        if d.get('m_Name') == 'CustomVariablesConfiguration':
            print('VARS', d)
    except Exception as exc:
        print(type(exc).__name__, str(exc)[:200])
p = w / 'resources/Data/StreamingAssets/aa/Switch'
env = UnityPy.load(str(next(p.glob('naninovel-scripts*'))))
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    d = o.read_typetree()
    if d['m_Name'] not in ('Start', 'Title', 's_com1'):
        continue
    for r in d['references']['RefIds']:
        s = json.dumps(r, ensure_ascii=False)
        if 'g_name' in s and r['type']['class'] in ('BeginIf', 'SetCustomVariable', 'InputCustomVariable'):
            print('SCRIPT', d['m_Name'], s)
