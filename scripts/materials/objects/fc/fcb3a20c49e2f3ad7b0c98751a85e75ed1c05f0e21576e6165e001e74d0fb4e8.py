raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, inspect
sys.path.insert(0, str(Path(_ptp_config.value('input_ab3031a2db')) / 'pythonpkgs'))
import UnityPy
w = Path(_ptp_config.value('input_ab3031a2db'))
e = UnityPy.load(str(w / 'windows_packages' / 'package6' / 'scriptdatas'))
o = next((x for x in e.objects if x.type.name == 'TextAsset'))
print('object_dict', [(k, type(v).__name__, repr(v)[:120]) for k, v in o.__dict__.items()])
print('object_dir', [n for n in dir(o) if not n.startswith('_')])
print('reader_dict', [(k, type(v).__name__, repr(v)[:160]) for k, v in o.reader.__dict__.items()])
print('raw_size', len(o.get_raw_data()), 'raw_head', o.get_raw_data()[:80].hex())
print('reader class', type(o.reader), inspect.getsource(type(o.reader).__class__)[:100] if False else '')
