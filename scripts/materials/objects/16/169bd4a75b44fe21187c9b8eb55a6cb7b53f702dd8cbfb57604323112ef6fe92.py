raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy, json, hashlib
from pathlib import Path
from collections import Counter
from pprint import pprint
paths = {'source': _ptp_config.value('input_4371827082'), 'patch': _ptp_config.value('input_4545153d5f')}
out = {}
for label, path in paths.items():
    env = UnityPy.load(path)
    byid = {o.path_id: o for o in env.objects}
    fonts = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            name = o.peek_name() or ''
            t = o.read_typetree()
        except Exception as e:
            continue
        if not name.endswith(' SDF'):
            continue
        chars = t.get('m_CharacterTable', [])
        glyphs = t.get('m_GlyphTable', [])
        idx = {g.get('m_Index'): g for g in glyphs}
        rects = []
        cps = []
        for ch in chars:
            cp = ch.get('m_Unicode')
            cps.append(cp)
            gi = ch.get('m_GlyphIndex')
            g = idx.get(gi)
            if g:
                r = g.get('m_GlyphRect', {})
                m = g.get('m_Metrics', {})
                rects.append((r.get('m_Width', 0), r.get('m_Height', 0), r.get('m_X', 0), r.get('m_Y', 0), m.get('m_Width', 0), m.get('m_Height', 0), m.get('m_HorizontalBearingX', 0), m.get('m_HorizontalBearingY', 0), m.get('m_HorizontalAdvance', 0)))
        texrefs = t.get('m_AtlasTextures', [])
        texinfo = []
        for tr in texrefs:
            tex = byid.get(tr.get('m_PathID'))
            try:
                x = tex.read()
                texinfo.append({'pid': tex.path_id, 'name': tex.peek_name(), 'dims': list(x.image.size), 'format': x.m_TextureFormat, 'rawlen': len(x.image.tobytes()), 'imghash': hashlib.sha256(x.image.tobytes()).hexdigest()})
            except Exception as e:
                texinfo.append({'error': str(e), 'pid': tr})
        matref = t.get('m_Material', {})
        mat = byid.get(matref.get('m_PathID'))
        matinfo = {}
        if mat:
            try:
                mt = mat.read_typetree()
                matinfo = {'name': mt.get('m_Name'), 'keywords': mt.get('m_ValidKeywords'), 'tags': mt.get('m_StringTagMap'), 'floats': mt.get('m_SavedProperties', {}).get('m_Floats'), 'colors': mt.get('m_SavedProperties', {}).get('m_Colors'), 'textures': mt.get('m_SavedProperties', {}).get('m_TexEnvs')}
            except Exception as e:
                matinfo = {'error': str(e)}
        fonts.append({'path_id': o.path_id, 'name': name, 'faceinfo': t.get('m_FaceInfo'), 'atlasdims': [t.get('m_AtlasWidth'), t.get('m_AtlasHeight')], 'padding': t.get('m_AtlasPadding'), 'charcount': len(chars), 'glyphcount': len(glyphs), 'codepoints': sorted(set(cps)), 'missing_glyph': len(chars) - len(rects), 'glyph_index_duplicates': len(glyphs) - len(idx), 'rect_stats': {'w': Counter((r[0] for r in rects)).most_common(10), 'h': Counter((r[1] for r in rects)).most_common(10), 'extent': [min((r[2] for r in rects), default=0), min((r[3] for r in rects), default=0), max((r[2] + r[0] for r in rects), default=0), max((r[3] + r[1] for r in rects), default=0)], 'area': sum((r[0] * r[1] for r in rects)), 'bad_bounds': sum((r[2] + r[0] > t.get('m_AtlasWidth', 0) or r[3] + r[1] > t.get('m_AtlasHeight', 0) for r in rects))}, 'metric_samples': rects[:6], 'textures': texinfo, 'material': matinfo})
    out[label] = fonts
outfile = Path(_ptp_config.value('input_915dc4a11e'))
outfile.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
for label, fonts in out.items():
    print('\n##', label)
    for f in fonts:
        print(f['path_id'], f['name'], 'chars/glyphs', f['charcount'], f['glyphcount'], 'atlas', f['atlasdims'], 'metrics', f['faceinfo'], 'padding', f['padding'])
        print('  rect stats', f['rect_stats'], 'textures', f['textures'])
        print('  material', f['material'])
