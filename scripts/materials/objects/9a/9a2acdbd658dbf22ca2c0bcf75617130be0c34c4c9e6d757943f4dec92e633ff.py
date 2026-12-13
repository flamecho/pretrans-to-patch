raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, json, sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root = Path(_ptp_config.value('input_cd221236d9'))
files = [p for p in root.iterdir() if p.is_file() and (not p.name.endswith('.resS')) and (p.name not in ('RuntimeInitializeOnLoads.json', 'ScriptingAssemblies.json', 'boot.config'))]
for p in files:
    try:
        env = UnityPy.load(str(p))
        hits = []
        for o in env.objects:
            typ = o.type.name
            n = o.peek_name() or ''
            if typ == 'MonoBehaviour':
                try:
                    tr = o.read_typetree()
                    script = tr.get('m_Script', {})
                    hits.append((o.path_id, n, tr.get('m_EditorClassIdentifier'), list(tr.keys())[:14]))
                except Exception as e:
                    hits.append((o.path_id, n, '<tree err ' + str(e)[:50] + '>', []))
            elif typ in ('Font', 'TMP_FontAsset') or ('font' in n.lower() and typ in ('Material', 'Texture2D')):
                hits.append((o.path_id, typ, n))
        if hits:
            print('\nFILE', p.name, 'objects', len(env.objects))
            for h in hits[:200]:
                print(' ', repr(h))
    except Exception as e:
        print('FILEERR', p.name, repr(e)[:180])
