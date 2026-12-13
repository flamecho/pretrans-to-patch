raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, sys, json
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
base = Path(_ptp_config.value('input_05187f7500'))
for fn in ['font', 'font_jp']:
    p = base / fn
    env = UnityPy.load(str(p))
    print('\n', fn, p.stat().st_size, 'objects', len(env.objects), 'files', [(str(x)[:70], len(env.objects)) for x in env.files])
    for o in env.objects:
        n = o.peek_name() or ''
        if o.type.name in ('MonoBehaviour', 'Font', 'Material', 'Texture2D', 'TextAsset'):
            print(o.type.name, o.path_id, repr(n))
            if o.type.name == 'MonoBehaviour' and ('SDF' in n or 'font' in n.lower()):
                try:
                    t = o.read_typetree()
                    print(' fields', t.keys())
                    print(' family', t.get('m_FamilyName'), 'style', t.get('m_StyleName'), 'glyphs', len(t.get('m_CharacterTable', [])), 'atlas', t.get('m_AtlasWidth'), t.get('m_AtlasHeight'))
                except Exception as e:
                    print(' tree error', e)
