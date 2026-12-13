raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, json
from pathlib import Path
base = Path(_ptp_config.value('input_ce4c1222a2'))
for rel in ['resources.assets', 'StreamingAssets\\scene\\scene_jp', 'StreamingAssets\\font\\font_jp']:
    p = base / rel
    print('\n===', rel, p.exists(), p.stat().st_size if p.exists() else None)
    if not p.exists():
        continue
    env = UnityPy.load(str(p))
    for o in env.objects:
        n = o.peek_name() or ''
        if o.type.name in ('MonoBehaviour', 'TextAsset', 'Font', 'Texture2D', 'Material'):
            if any((x in n.lower() for x in ('font', 'text', 'setting', 'option', 'tmp', 'system', 'info'))) or o.type.name == 'TextAsset':
                print(o.type.name, o.path_id, repr(n))
                if o.type.name == 'MonoBehaviour':
                    try:
                        t = o.read_typetree()
                        print('  editor=', t.get('m_EditorClassIdentifier'), 'keys=', list(t.keys())[:18])
                        for k, v in t.items():
                            if 'font' in k.lower() or k in ('m_text', 'm_Text', 'm_Name'):
                                print('   ', k, repr(v)[:200])
                    except Exception as e:
                        print('  parse_err', str(e)[:160])
                if o.type.name == 'TextAsset':
                    try:
                        t = o.read_typetree()
                        raw = t.get('m_Script', b'')
                        s = raw.decode('utf-8-sig', errors='replace') if isinstance(raw, (bytes, bytearray)) else str(raw)
                        if any((x in n.lower() for x in ('systemtext', 'system'))):
                            print('  TEXT', s[:6000])
                    except Exception as e:
                        print('  text_err', e)
