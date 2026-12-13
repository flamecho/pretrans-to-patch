raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy, json
base = Path(_ptp_config.value('input_fc997489fa'))
for path in [base / 'StreamingAssets' / 'font' / 'font_jp', base / 'resources.assets']:
    env = UnityPy.load(str(path))
    print('\n', path.name)
    for o in env.objects:
        if o.type.name == 'MonoBehaviour':
            try:
                n = o.peek_name() or ''
            except:
                n = ''
            if 'SDF' in n:
                try:
                    t = o.read_typetree()
                except Exception as e:
                    print('TREEERR', n, repr(str(e)))
                    continue
                print('FONT', o.path_id, n, 'keys', list(t.keys()))
                for k, v in t.items():
                    if k in ('m_fontInfo', 'm_FaceInfo', 'm_FaceInfo_Legacy', 'm_AtlasWidth', 'm_AtlasHeight', 'm_AtlasPadding', 'm_AtlasPopulationMode', 'm_AtlasTextures', 'm_Material', 'm_SourceFontFile', 'm_CharacterTable', 'm_GlyphTable', 'm_UsedGlyphRects', 'm_FreeGlyphRects', 'm_FallbackFontAssetTable', 'm_AtlasTextureIndex', 'm_GlyphIndexList', 'm_GlyphsToPack', 'm_AtlasRenderMode', 'm_IsMultiAtlasTexturesEnabled'):
                        print(' ', k, type(v).__name__, 'len=' + str(len(v)) if hasattr(v, '__len__') else repr(v)[:200])
                        if k in ('m_FaceInfo', 'm_FaceInfo_Legacy', 'm_fontInfo'):
                            print('   ', repr(v)[:1800])
                break
