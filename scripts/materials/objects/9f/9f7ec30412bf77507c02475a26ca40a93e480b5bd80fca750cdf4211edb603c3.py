raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, collections, json
p = Path(_ptp_config.value('input_f1f6b1aa1e'))
e = UnityPy.load(str(p))
objs = {o.path_id: o for o in e.objects}
for o in e.objects:
    if o.type.name != 'MonoBehaviour' or not (o.peek_name() or '').endswith(' SDF'):
        continue
    t = o.read_typetree()
    print('\nFONT', o.path_id, o.peek_name(), 'glyphs', len(t['m_GlyphTable']), 'chars', len(t['m_CharacterTable']), 'render', t['m_AtlasRenderMode'], 'padding', t['m_AtlasPadding'], 'dims', t['m_AtlasWidth'], t['m_AtlasHeight'])
    if o.peek_name() == 'FOT-TsukuBMinPr6-D SDF':
        gs = t['m_GlyphTable']
        dims = collections.Counter(((g['m_GlyphRect']['m_Width'], g['m_GlyphRect']['m_Height']) for g in gs))
        print('rectdims count', len(dims), 'common', dims.most_common(20))
        print('metric widths/heights', collections.Counter(((round(g['m_Metrics']['m_Width'], 2), round(g['m_Metrics']['m_Height'], 2)) for g in gs)).most_common(10))
        charmap = {c['m_Unicode']: c for c in t['m_CharacterTable']}
        byidx = {g['m_Index']: g for g in gs}
        for ch in '的一不国和生日人心夜 ABCxyz，。、！？…—“”':
            c = charmap.get(ord(ch))
            g = byidx.get(c['m_GlyphIndex'] if c else None)
            if g:
                print(repr(ch), c, 'glyph', g)
        mat = objs[t['m_Material']['m_PathID']].read_typetree()
        print('MAT', mat.get('m_Name'), 'keywords', mat.get('m_ValidKeywords'), 'floats', mat.get('m_SavedProperties', {}).get('m_Floats'), 'colors', mat.get('m_SavedProperties', {}).get('m_Colors'))
        tex = objs[t['m_AtlasTextures'][0]['m_PathID']].read()
        print('TEX size', tex.m_Width, tex.m_Height, 'format', tex.m_TextureFormat, 'stream', tex.m_StreamData, 'platform', tex.object_reader.platform, 'platformblob', bytes(tex.m_PlatformBlob).hex(), 'data', len(tex.image_data), 'image', tex.image.mode)
        im = tex.image
        for ch in '的一不国和生日人心夜':
            g = byidx[charmap[ord(ch)]['m_GlyphIndex']]
            r = g['m_GlyphRect']
            x, y, w, h = [r[k] for k in ('m_X', 'm_Y', 'm_Width', 'm_Height')]
            crop = im.crop((x, im.height - (y + h), x + w, im.height - y)).getchannel('A')
            hist = crop.histogram()
            print('alpha', ch, 'bbox', crop.getbbox(), 'range', crop.getextrema(), 'p50', crop.getpixel((w // 2, h // 2)), 'hist around', sum(hist[120:136]), 'n', w * h)
