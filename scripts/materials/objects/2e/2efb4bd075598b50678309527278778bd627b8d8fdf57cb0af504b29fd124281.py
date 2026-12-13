raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from pathlib import Path
import sys, json
w = Path(_ptp_config.value('input_a3f8009d25'))
sys.path.insert(0, str(w / 'pydeps'))
import UnityPy
bundle = next((w / 'update/Data/StreamingAssets/aa/Switch').glob('scenario_talk_data_assets_all_*.bundle'))
env = UnityPy.load(str(bundle))
for o in env.objects:
    if o.type.name == 'MonoBehaviour':
        t = o.read_typetree()
        if t.get('m_Name') == 'EV000-000':
            print('obj', o.path_id, len(t['dataList']))
            for row in t['dataList']:
                if row['lineNumber'] in [827, 976, 1642]:
                    print(row)
            break
