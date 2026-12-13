raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, collections
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_61dce60de2'))
sys.path.insert(0, str(w / 'pythonpkgs'))
import UnityPy
for fname in ('message_base', 'scriptdatas'):
    p = w / 'windows_packages' / 'package6' / fname
    env = UnityPy.load(str(p))
    print('\n', fname)
    for obj in env.objects:
        print(obj.type.name, obj.path_id, repr(getattr(obj.read(), 'm_Name', None)))
        if obj.type.name == 'TextAsset':
            s = obj.read().m_Script
            print('chars', len(s), 'head', repr(s[:4000]))
            if fname == 'message_base':
                (w / 'messageBase_Asset.txt').write_text(s, encoding='utf-8', newline='\n')
