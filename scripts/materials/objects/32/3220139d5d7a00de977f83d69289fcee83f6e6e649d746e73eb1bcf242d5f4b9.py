raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, json
p = Path(_ptp_config.value('input_421db5e1ed'))
env = UnityPy.load(str(p))
out = []
for o in env.objects:
    typ = o.type.name
    try:
        name = o.peek_name() or ''
    except:
        name = ''
    if typ == 'MonoBehaviour' and ('SDF' in name or 'font' in name.lower() or 'tsuku' in name.lower()):
        try:
            t = o.read_typetree()
        except Exception as e:
            t = {'ERROR': str(e)}
        info = {'path_id': o.path_id, 'name': name, 'keys': list(t.keys())}
        for k, v in t.items():
            if k in ['m_Name', 'm_fontInfo', 'm_FaceInfo', 'm_FaceInfo_Legacy', 'm_AtlasWidth', 'm_AtlasHeight', 'm_AtlasPadding', 'm_AtlasPopulationMode', 'm_AtlasTextures', 'm_Material', 'm_SourceFontFile', 'm_CharacterTable', 'm_GlyphTable', 'm_UsedGlyphRects', 'm_FreeGlyphRects', 'm_IsMultiAtlasTexturesEnabled', 'm_FallbackFontAssetTable']:
                if isinstance(v, (str, int, float, bool, type(None))):
                    info[k] = v
                elif isinstance(v, list):
                    info[k + '_count'] = len(v)
                elif isinstance(v, dict):
                    info[k + '_keys'] = list(v.keys())
        out.append(info)
cons = []
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    try:
        t = o.read_typetree()
    except:
        continue
    refs = []
    for k, v in t.items():
        if isinstance(v, dict) and ('m_FileID' in v and 'm_PathID' in v):
            refs.append((k, v))
    if any(('font' in k.lower() for k, v in refs)):
        cons.append({'path_id': o.path_id, 'name': t.get('m_Name', o.peek_name()), 'script': t.get('m_Script'), 'font_refs': [(k, v) for k, v in refs if 'font' in k.lower()]})
Path(_ptp_config.value('input_9e58a09bee')).write_text(json.dumps({'fonts': out, 'consumers': cons}, ensure_ascii=False, indent=2), encoding='utf-8')
print('fonts', len(out), 'consumers', len(cons))
for f in out:
    print(f)
print('consumers first', cons[:25])
