raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, collections
sys.path.insert(0, str(Path(_ptp_config.value('input_28b092e6df')) / 'pythonpkgs'))
import UnityPy
for f in (Path(_ptp_config.value('input_76c23b07a3')), Path(_ptp_config.value('input_f92ddcbff9'))):
    e = UnityPy.load(str(f))
    c = collections.Counter((x.type.name for x in e.objects))
    print(f.name, f.stat().st_size, len(e.objects), c)
    print('textassets', [(x.read().m_Name, len(x.read().m_Script)) for x in e.objects if x.type.name == 'TextAsset'])
