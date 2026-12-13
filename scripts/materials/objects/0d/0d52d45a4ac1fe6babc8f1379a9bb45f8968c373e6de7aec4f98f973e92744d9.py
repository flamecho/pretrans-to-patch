raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, json
root = Path(_ptp_config.value('input_a8c6502286'))
for fn in [root / 'StreamingAssets' / 'font' / 'font_jp', root / 'StreamingAssets' / 'scene' / 'scene_jp']:
    env = UnityPy.load(str(fn))
    print('\nFILE', fn.name)
    print('externals', [(i, getattr(x, 'path', None), repr(x)[:250]) for i, x in enumerate(getattr(env.file, 'externals', []))])
    for o in env.objects:
        if o.type.name in ('MonoBehaviour', 'Texture2D', 'Material'):
            try:
                name = o.peek_name() or ''
            except:
                name = ''
            if o.type.name == 'MonoBehaviour' and 'SDF' in name:
                t = o.read_typetree()
                print('FONT', o.path_id, name, 'face', t.get('m_FaceInfo'), 'atlas', [(r.get('m_FileID'), r.get('m_PathID')) for r in t.get('m_AtlasTextures', [])], 'mat', t.get('m_Material'))
            elif o.type.name in ('Texture2D', 'Material') and ('atlas' in name.lower() or 'material' in name.lower() or 'sdf' in name.lower()):
                try:
                    t = o.read_typetree()
                    if o.type.name == 'Texture2D':
                        print('TEX', o.path_id, name, t.get('m_Width'), t.get('m_Height'), t.get('m_TextureFormat'), t.get('m_MipCount'), len(t.get('image data', b'')))
                    else:
                        print('MAT', o.path_id, name, 'shader', t.get('m_Shader'), 'tex', t.get('m_SavedProperties', {}).get('m_TexEnvs'))
                except Exception as e:
                    print('OBJECTERR', o.type.name, o.path_id, name, repr(e))
    if fn.name == 'scene_jp':
        comps = {}
        gos = {}
        transforms = {}
        for o in env.objects:
            try:
                typ = o.type.name
                if typ == 'MonoBehaviour':
                    t = o.read_typetree()
                    if 'm_fontAsset' in t or 'm_GlobalFontAsset' in t:
                        comps[o.path_id] = (t.get('m_Name', ''), t)
                elif typ == 'GameObject':
                    t = o.read_typetree()
                    gos[o.path_id] = (t.get('m_Name', ''), [c.get('component', {}).get('m_PathID') for c in t.get('m_Component', [])])
                elif typ == 'Transform':
                    t = o.read_typetree()
                    transforms[o.path_id] = t
            except:
                pass
        comp_to_go = {}
        for gid, (gn, ids) in gos.items():
            for cid in ids:
                if cid in comps:
                    comp_to_go[cid] = gn
        for cid, (nm, t) in comps.items():
            print('CONSUMER', cid, comp_to_go.get(cid), nm, 'font', t.get('m_fontAsset', t.get('m_GlobalFontAsset')), 'text', repr(t.get('m_text'))[:100], 'size', t.get('m_fontSize'))
