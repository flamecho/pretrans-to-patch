raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from pathlib import Path
import sys
w = Path(_ptp_config.value('input_bfee9d1d34'))
sys.path.insert(0, str(w / 'pydeps'))
import UnityPy
bundle = next((w / 'update/Data/StreamingAssets/aa/Switch').glob('scenario_talk_data_assets_all_*.bundle'))
env = UnityPy.load(str(bundle))
print('source', bundle.name, bundle.stat().st_size, 'objects', len(env.objects))
for obj in env.objects:
    if obj.type.name == 'MonoBehaviour':
        t = obj.read_typetree()
        print('mono', obj.path_id, t.get('m_Name'), list(t.keys()))
        for k, v in t.items():
            if isinstance(v, list):
                print(' list', k, len(v), type(v[0]).__name__ if v else None)
                if v and isinstance(v[0], dict):
                    print(' first keys', list(v[0]), 'first', str(v[0])[:700])
        break
print('file', type(env.file), [x for x in dir(env.file) if 'save' in x.lower()])
