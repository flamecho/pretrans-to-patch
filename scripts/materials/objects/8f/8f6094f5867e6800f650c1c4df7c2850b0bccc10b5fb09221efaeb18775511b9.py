raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
from pathlib import Path
from collections import Counter
import UnityPy, struct, json
w = Path(_ptp_config.value('input_d8bd42d668'))
e = UnityPy.load(str(w / 'original/Data/data.unity3d'))
scripts = {}
for o in e.objects:
    if o.type.name == 'MonoScript':
        t = o.read_typetree()
        scripts[o.assets_file.name, o.path_id] = {k: v for k, v in t.items() if k in ['m_ClassName', 'm_Namespace', 'm_AssemblyName', 'm_Name']}
print('SCRIPTS', len(scripts))
failed = []
for o in e.objects:
    if o.type.name == 'MonoBehaviour' and o.serialized_type.script_id.hex() == '09a0a41a483f070b041e583b0446a0fc':
        raw = o.get_raw_data()
        go = struct.unpack_from('<iq', raw, 0)
        sr = struct.unpack_from('<iq', raw, 16)
        externals = [str(x.name) for x in o.assets_file.externals]
        owner = o.assets_file.name if sr[0] == 0 else externals[sr[0] - 1]
        match = [t for (file, pid), t in scripts.items() if pid == sr[1] and file == owner]
        rec = {'file': o.assets_file.name, 'id': o.path_id, 'bytes': len(raw), 'gameobject': go, 'script': sr, 'script_file': owner, 'class': match}
        failed.append(rec)
print(json.dumps(failed[:5], ensure_ascii=False, indent=2))
(w / 'reports/unresolved_objects.json').write_text(json.dumps(failed, ensure_ascii=False, indent=2), encoding='utf-8')
x = json.loads((w / 'reports/font_widget_inventory.json').read_text(encoding='utf-8'))
for k, v in x.items():
    if k.startswith('original/'):
        for r in v['widgets']:
            if 'm_text' in r['tree']:
                t = r['tree']
                print(k, r['path_id'], t['m_text'][:35], t['m_fontSize'], t['m_fontStyle'], t['m_fontAsset'], t['m_sharedMaterial'])
