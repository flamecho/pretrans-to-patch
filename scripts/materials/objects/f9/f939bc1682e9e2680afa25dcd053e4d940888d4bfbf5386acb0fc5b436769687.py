raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
for label, p in [('SOURCE', _ptp_config.value('input_3fa8ac8556')), ('PATCH', _ptp_config.value('input_22c7dd8f3c'))]:
    e = UnityPy.load(p)
    by = {o.path_id: o for o in e.objects}
    print('\n', label)
    for o in e.objects:
        if o.type.name != 'MonoBehaviour' or not (o.peek_name() or '').endswith(' SDF'):
            continue
        t = o.read_typetree()
        ref = t.get('m_Material', {}).get('m_PathID')
        mat = by.get(ref)
        if mat:
            mt = mat.read_typetree()
            props = mt.get('m_SavedProperties', {})
            fs = dict(props.get('m_Floats', []))
            kws = mt.get('m_ValidKeywords', [])
        else:
            fs = {}
            kws = []
        face = t.get('m_FaceInfo', {})
        print(o.peek_name(), 'path', o.path_id, 'family', face.get('m_FamilyName'), face.get('m_StyleName'), 'face-size', face.get('m_PointSize'), 'char/glyph', len(t.get('m_CharacterTable', [])), len(t.get('m_GlyphTable', [])), 'atlas', [x.get('m_PathID') for x in t.get('m_AtlasTextures', [])], 'dim', t.get('m_AtlasWidth'), t.get('m_AtlasHeight'), 'pad', t.get('m_AtlasPadding'), 'render', t.get('m_AtlasRenderMode'))
        print('  mat', mt.get('m_Name') if mat else None, 'keywords', kws, 'gradient', fs.get('_GradientScale'), 'weightNormal', fs.get('_WeightNormal'), 'weightBold', fs.get('_WeightBold'), 'outline', fs.get('_OutlineWidth'), 'underlay', fs.get('_UnderlayDilate'), fs.get('_UnderlayOffsetX'), fs.get('_UnderlayOffsetY'), fs.get('_UnderlaySoftness'))
