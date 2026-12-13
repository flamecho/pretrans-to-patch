raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
p = Path(_ptp_config.value('input_e0bb2b63ec'))
env = UnityPy.load(str(p))
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    n = o.peek_name() or ''
    if 'SDF' not in n:
        continue
    t = o.read_typetree()
    f = t['m_FaceInfo']
    fi = t.get('m_fontInfo', {})
    print('\n', n, 'pathID', o.path_id, 'fontface', f.get('m_FamilyName'), f.get('m_StyleName'), 'size', f.get('m_PointSize'), 'scale', f.get('m_Scale'), 'line', f.get('m_LineHeight'), 'asc', f.get('m_AscentLine'), 'base', f.get('m_Baseline'), 'desc', f.get('m_DescentLine'))
    print('atlas', t.get('m_AtlasWidth'), t.get('m_AtlasHeight'), 'pad', t.get('m_AtlasPadding'), 'mode', t.get('m_AtlasRenderMode'), 'char/glyph', len(t.get('m_CharacterTable', [])), len(t.get('m_GlyphTable', [])))
    print('fontinfo', fi)
    print('sourcefile', t.get('m_SourceFontFile'), 'path', t.get('m_SourceFontFilePath'), 'atlasrefs', t.get('m_AtlasTextures'), 'material', t.get('m_Material'))
    ctab = t.get('m_CharacterTable', [])
    for s in ['私', '春', '光', '心', '恋', '約', '束', '王', '花', '星', '夜', '雨', '魔', '人', '生', '月', '手', '見', '時', '夢']:
        code = ord(s)
        ent = next((x for x in ctab if x.get('m_Unicode') == code), None)
        if ent:
            g = ent.get('m_Glyph', {})
            gm = g.get('m_Metrics', {})
            gr = g.get('m_GlyphRect', {})
            print(f"  {s} U+{code:04X} gid={g.get('m_Index')} rect={gr} metrics={gm}")
