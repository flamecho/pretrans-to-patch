raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from continue_native_v011 import *
import struct

def main():
    env = UnityPy.load(str(next(AA.glob('prefab_assets_all_*.bundle'))))
    for obj in env.objects:
        if obj.type.name == 'MonoBehaviour':
            t = obj.read_typetree()
            if 'm_GlyphTable' in t:
                print('FONT', obj.path_id, t['m_Name'], {k: v for k, v in t.items() if k not in ('m_GlyphTable', 'm_CharacterTable', 'm_UsedGlyphRects', 'm_FreeGlyphRects', 'm_FontFeatureTable')})
                gids = {x['m_Unicode']: x['m_GlyphIndex'] for x in t['m_CharacterTable']}
                glyphs = {x['m_Index']: x for x in t['m_GlyphTable']}
                print('SAMPLES', [(c, glyphs.get(gids.get(ord(c)))) for c in 'あ愛。 Ａ'])
        if obj.type.name == 'Material':
            print('MAT', obj.path_id, obj.read_typetree())
        if obj.type.name == 'Texture2D':
            t = obj.read_typetree()
            print('TEX', obj.path_id, t)
    copies = json.loads((EVIDENCE / 'native_font_copies.json').read_text(encoding='utf-8'))
    print('COPIES', [(r['member'], r['path_id'], r['name'], len(r['tree']['m_CharacterTable']), r['tree'].get('m_AtlasTextures'), r['tree'].get('m_FaceInfo')) for r in copies])
    consumers = json.loads((BUILD11 / 'text_consumers.json').read_text(encoding='utf-8'))
    for r in consumers:
        if r['member'] in ('Data/level0', 'Data/level2', 'Data/level9') or r['name'] in ('MwText', 'MwName', 'NovelText', 'CenterText'):
            print('RECT', r['member'], r['path_id'], r['name'], {k: v for k, v in r['tree'].items() if any((s in k.lower() for s in ('size', 'spacing', 'margin', 'wrap', 'overflow', 'fontasset', 'align')))}, r['rect'])
if __name__ == '__main__':
    main()
