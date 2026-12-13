raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import UnityPy
from fontTools.ttLib import TTFont
from pathlib import Path
from collections import Counter
fontpath = Path(_ptp_config.value('input_fe0930e3f3'))
tt = TTFont(fontpath)
cmap = set().union(*(set(t.cmap.keys()) for t in tt['cmap'].tables))
print('font name', [(n.nameID, n.toUnicode()) for n in tt['name'].names if n.nameID in (1, 2, 4, 6)][:16])
print('unitsPerEm', tt['head'].unitsPerEm, 'cmap size', len(cmap))
for label, path in [('PATCH', _ptp_config.value('input_cea1e72f83')), ('SOURCE', _ptp_config.value('input_382a60f024'))]:
    env = UnityPy.load(path)
    print('\n', label)
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        name = o.peek_name() or ''
        if not name.endswith(' SDF'):
            continue
        t = o.read_typetree()
        chars = t.get('m_CharacterTable', [])
        cps = {x.get('m_Unicode') for x in chars if isinstance(x.get('m_Unicode'), int)}
        missing = sorted(cps - cmap)
        print(name, 'n=', len(cps), 'unique=', len(cps), 'font_missing=', len(missing), 'sample=', ''.join((chr(x) for x in missing[:100] if 0 < x <= 1114111)))
        if label == 'PATCH':
            print('  missinghex=', [hex(x) for x in missing[:100]])
            for cp in [30340, 19968, 19981, 22269, 21644, 29983, 26085, 20154, 24515, 22812, 12288, 8230, 8212, 12540]:
                ce = next((x for x in chars if x['m_Unicode'] == cp), None)
                if ce:
                    print('  char', hex(cp), ce)
    if label == 'PATCH':
        for o in env.objects:
            if o.type.name == 'Texture2D' and 'Atlas' in (o.peek_name() or ''):
                tree = o.read_typetree()
                print('texture typetree fields', [(k, len(v) if isinstance(v, (bytes, bytearray, list)) else v) for k, v in tree.items() if k in ('m_Width', 'm_Height', 'm_TextureFormat', 'm_CompleteImageSize', 'm_MipCount', 'm_ImageData', 'm_StreamData', 'm_PlatformBlob', 'm_IsReadable', 'm_StreamingMipmaps', 'm_ColorSpace')])
                tex = o.read()
                print('texture image', tex.image.size, tex.image.mode, 'bbox', tex.image.getbbox(), 'sample px', tex.image.getpixel((100, 100)), tex.image.getpixel((4020, 4000)))
                break
        if o.type.name == 'MonoBehaviour' and (o.peek_name() or '').startswith('FOT-TsukuBMinPr6-D SDF'):
            t = o.read_typetree()
            print('font tree fields', list(t.keys()))
            for key in ('m_WeightTable', 'm_GlyphTable', 'm_CharacterTable', 'm_FontFeatureTable'):
                v = t.get(key)
                print(' ', key, type(v).__name__, len(v) if hasattr(v, '__len__') else '')
            glyphs = t.get('m_GlyphTable', [])
            by = {g['m_Index']: g for g in glyphs}
            for ch in t.get('m_CharacterTable', [])[:3]:
                print('  glyph sample', ch, by.get(ch['m_GlyphIndex']))
            break
