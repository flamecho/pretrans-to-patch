raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
p = Path(_ptp_config.value('input_e1863b6a4e'))
env = UnityPy.load(str(p))
byid = {o.path_id: o for o in env.objects}
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    try:
        name = o.peek_name() or ''
    except Exception:
        name = ''
    if name != 'FOT-TsukuBMinPr6-D SDF':
        continue
    t = o.read_typetree()
    chars = {int(e['m_Unicode']): e for e in t['m_CharacterTable'] if isinstance(e.get('m_Unicode'), int)}
    print('TEXT', repr('的一不国和生日人心夜'), 'PRESENT', [ord(c) in chars for c in '的一不国和生日人心夜'])
    for c in '的一不国和生日人心夜':
        ce = chars[ord(c)]
        gi = int(ce['m_GlyphIndex']) - 1
        g = t['m_GlyphTable'][gi]
        print('GLYPH', repr(c), 'char', repr(ce), 'entry', repr(g))
    mat = byid[t['m_Material']['m_PathID']].read_typetree()
    print('MATERIAL_KEYS', list(mat.keys()))
    for k, v in mat.items():
        print('MAT', k, repr(v)[:10000])
    tex = byid[t['m_AtlasTextures'][0]['m_PathID']].read().image
    print('ATLAS', tex.mode, tex.size, 'alpha extrema', tex.getchannel('A').getextrema(), 'alpha histogram nonzero', sum(tex.getchannel('A').histogram()[1:]))
    break
