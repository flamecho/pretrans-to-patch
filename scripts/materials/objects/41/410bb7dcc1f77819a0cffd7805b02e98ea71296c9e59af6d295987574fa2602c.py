raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
root = Path(_ptp_config.value('input_cb0fa2b1c2'))
for p in [root / 'resources.assets', root / 'StreamingAssets' / 'font' / 'font_jp', root / 'StreamingAssets' / 'scene' / 'scene_jp']:
    print('\nFILE', p, p.stat().st_size, p.read_bytes()[:16].hex())
    try:
        env = UnityPy.load(str(p))
        print('OBJECTS', len(env.objects))
        for o in env.objects:
            typ = o.type.name
            try:
                name = o.peek_name()
            except:
                name = ''
            if typ in ('MonoBehaviour', 'Font', 'TextAsset', 'Texture2D', 'Material', 'GameObject', 'TMP_FontAsset', 'TMP_SubMeshUI', 'CanvasRenderer', 'ScriptableObject') or 'font' in name.lower() or 'tsuku' in name.lower():
                print(o.path_id, typ, repr(name))
                if typ in ('MonoBehaviour', 'TMP_FontAsset', 'Material'):
                    try:
                        t = o.read_typetree()
                        s = str(t)
                        if any((k in s.lower() for k in ['tsuku', 'fontasset', 'm_font', 'outline', 'weight', 'faceinfo'])):
                            print(s[:3500])
                    except Exception as e:
                        print('TREEERR', e)
    except Exception as e:
        print('LOADERR', type(e).__name__, e)
