raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import sys, json, hashlib
sys.stdout.reconfigure(encoding='utf-8')
work = Path(_ptp_config.value('input_e27e0a47cb'))
sys.path.insert(0, str(work / 'pythonpkgs'))
import UnityPy
base = work / 'windows_packages' / 'package6'
for nm in ('scriptdatas', 'scriptpoints', 'message_base'):
    p = base / nm
    env = UnityPy.load(str(p))
    print('\n###', nm, p.stat().st_size, 'assets', len(env.objects))
    for obj in env.objects:
        if obj.type.name != 'TextAsset':
            continue
        d = obj.read()
        s = d.m_Script
        print('name=', d.m_Name, 'chars=', len(s), 'bytes_utf8=', len(s.encode('utf-8')), 'sha256_utf8=', hashlib.sha256(s.encode('utf-8')).hexdigest(), 'reprhead=', repr(s[:1000]))
        print('slash_n_count=', s.count('\\n'), 'literal_newline=', s.count('\n'), 'tab_count=', s.count('\t'), 'message_count=', s.count('@@message'), 'choice_count=', s.count('@@select'), 'scenes_prefix=', s[:60].splitlines()[:3])
        if nm == 'scriptdatas':
            p2 = work / 'scriptDatas_Asset.json'
            p2.write_text(s, encoding='utf-8', newline='\n')
            for decoder in ('json',):
                try:
                    dct = json.loads(s)
                    print('parsed type=', type(dct).__name__, 'entries=', len(dct) if hasattr(dct, '__len__') else None, 'keys_head=', list(dct)[:20])
                    from collections import Counter
                    if isinstance(dct, dict):
                        print('value types=', Counter((type(v).__name__ for v in dct.values())))
                    print('saved raw script text asset as scriptDatas_Asset.json')
                except Exception as e:
                    print('json error=', repr(e))
        if nm == 'scriptpoints':
            try:
                dct = json.loads(s)
                p2 = work / 'scriptPoints_Asset.json'
                p2.write_text(s, encoding='utf-8', newline='\n')
                print('parsed keys=', len(dct), 'first=', list(dct.items())[:20])
                print('saved points asset')
            except Exception as e:
                print('json error=', repr(e))
