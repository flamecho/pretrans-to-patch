raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, json, collections
from fontTools.ttLib import TTFont
base = Path(_ptp_config.value('input_a95b198a53'))
fontpath = base / 'StreamingAssets' / 'font' / 'font_jp'
env = UnityPy.load(str(fontpath))
byid = {o.path_id: o for o in env.objects}
chars = '的一不国和生日人心夜'
out = {'fonts': [], 'samples': []}
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    n = o.peek_name() or ''
    if not n.endswith(' SDF') or not n.startswith('FOT-Tsuku'):
        continue
    t = o.read_typetree()
    face = t['m_FaceInfo']
    mat = byid[t['m_Material']['m_PathID']].read_typetree()
    props = mat.get('m_SavedProperties', {})

    def pairs(ls):
        return {k: v for k, v in ls}
    floats = pairs(props.get('m_Floats', []))
    tex = t['m_AtlasTextures'][0]['m_PathID']
    texobj = byid[tex]
    im = texobj.read().image
    entmap = {e['m_Unicode']: e for e in t['m_CharacterTable']}
    fontout = {'name': n, 'path_id': o.path_id, 'face_family': face['m_FamilyName'], 'face_style': face['m_StyleName'], 'point_size': face['m_PointSize'], 'line_height': face['m_LineHeight'], 'ascent': face['m_AscentLine'], 'descent': face['m_DescentLine'], 'atlas_size': [t['m_AtlasWidth'], t['m_AtlasHeight']], 'atlas_padding': t['m_AtlasPadding'], 'glyph_count': len(t['m_GlyphTable']), 'material': mat.get('m_Name'), 'keywords': mat.get('m_ValidKeywords', []), 'effects': {k: floats.get(k) for k in ['_FaceDilate', '_OutlineWidth', '_OutlineSoftness', '_UnderlayDilate', '_UnderlayOffsetX', '_UnderlayOffsetY', '_UnderlaySoftness']}}
    out['fonts'].append(fontout)
    for ch in chars:
        e = entmap.get(ord(ch))
        assert e, f'missing U+{ord(ch):04X} {n}'
        gi = e['m_GlyphIndex'] - 1
        g = t['m_GlyphTable'][gi]
        assert g['m_Index'] == e['m_GlyphIndex']
        r = g['m_GlyphRect']
        x, y, w, h = (r[k] for k in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
        crop = im.crop((x, im.height - (y + h), x + w, im.height - y))
        extrema = crop.getextrema()
        out['samples'].append({'font': n, 'char': ch, 'codepoint': f'U+{ord(ch):04X}', 'rect': [x, y, w, h], 'metrics': g['m_Metrics'], 'alpha_extrema': extrema})
cand = Path(_ptp_config.value('input_6289116fd0'))
for name in ['SourceHanSerifSC-Regular.otf', 'SourceHanSerifSC-SemiBold.otf', 'SourceHanSerifSC-Bold.otf']:
    f = TTFont(str(cand / name))
    out.setdefault('candidate_fonts', []).append({'file': name, 'family': f['name'].getDebugName(1), 'subfamily': f['name'].getDebugName(2), 'version': f['name'].getDebugName(5), 'weight': f['OS/2'].usWeightClass, 'cmap': len(f.getBestCmap()), 'required_missing': [f'U+{ord(c):04X}' for c in chars if ord(c) not in f.getBestCmap()]})
Path(_ptp_config.value('input_7e0b6a83cd')).write_text(json.dumps(out, ensure_ascii=True, indent=2), encoding='utf-8')
for f in out['fonts']:
    print('FONT', json.dumps(f, ensure_ascii=True))
print('SAMPLES', len(out['samples']))
for s in out['samples'][:10]:
    print('GLYPH', json.dumps(s, ensure_ascii=True))
for c in out['candidate_fonts']:
    print('CAND', json.dumps(c, ensure_ascii=True))
