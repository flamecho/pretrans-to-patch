raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, traceback, hashlib
work = Path(_ptp_config.value('input_0f9de5f75e'))
sys.path.insert(0, str(work / 'pythonpkgs'))
import UnityPy
paths = [work / 'unity_core' / 'data.unity3d', work / 'windows_packages' / 'package6' / 'scriptdatas', work / 'windows_packages' / 'package6' / 'scriptpoints', work / 'windows_packages' / 'package6' / 'message_base']
for p in paths:
    print('\nFILE', p.name, p.stat().st_size)
    try:
        env = UnityPy.load(str(p))
        print('files', len(env.files), 'objects', len(env.objects))
        for j, o in enumerate(env.objects):
            try:
                d = o.read()
                name = getattr(d, 'name', None)
                typ = o.type.name
                info = {'i': j, 'path_id': o.path_id, 'type': typ, 'name': name, 'class_id': o.type.value, 'data_file': getattr(o.assets_file, 'name', None)}
                try:
                    info['structure_keys'] = list(d.__dict__.keys())[:20]
                except Exception:
                    pass
                if typ in ('MonoBehaviour', 'TextAsset'):
                    try:
                        info['tree_preview'] = str(o.read_typetree())[:3000]
                    except Exception as e:
                        info['tree_error'] = repr(e)
                print(json.dumps(info, ensure_ascii=False, default=str))
            except Exception as e:
                print(json.dumps({'i': j, 'path_id': o.path_id, 'type': o.type.name, 'error': repr(e)}))
    except Exception as e:
        print('LOAD_ERROR', repr(e))
        traceback.print_exc()
