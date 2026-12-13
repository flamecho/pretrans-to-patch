raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from pathlib import Path
import sys, hashlib
w = Path(_ptp_config.value('input_3031353237'))
sys.path.insert(0, str(w / 'pydeps'))
import UnityPy
for p in [next((w / 'update/Data/StreamingAssets/aa/Switch').glob('scenario_talk_data_assets_all_*.bundle')), next((w / 'update/Data/StreamingAssets/aa/Switch').glob('prefab_assets_all_*.bundle'))]:
    env = UnityPy.load(str(p))
    out = env.file.save()
    q = w / ('roundtrip_' + p.name)
    q.write_bytes(out)
    print(p.name, 'orig', p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest(), 'save', len(out), hashlib.sha256(out).hexdigest(), 'equal', p.read_bytes() == out, 'reload', len(UnityPy.load(str(q)).objects))
