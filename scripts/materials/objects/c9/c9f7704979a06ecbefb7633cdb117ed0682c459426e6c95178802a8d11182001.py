"""Bake the approved TMP font faces using the preview's exact glyph algorithm."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from copy import deepcopy
from collections import Counter
import io
import re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt
from fontTools.ttLib import TTFont
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from make_font_preview import DIAGNOSTIC
FONT_NODE = TypeTreeNode.from_list(load(ANALYSIS / 'component-nodes.json')['TMPro.TMP_FontAsset'])
FONT_MAP = {('sharedassets0.assets', 804): 'ChillRoundFRegular.otf', ('sharedassets0.assets', 805): 'SourceHanSerifSC-ExtraLight.otf', ('sharedassets0.assets', 809): 'SourceHanSansSC-Medium.otf', ('sharedassets0.assets', 811): 'SourceHanSansSC-Regular.otf', ('resources.assets', 477): 'SourceHanSansSC-Regular.otf'}

def visible_characters(strings):
    tag = re.compile('</?[A-Za-z][A-Za-z0-9_]*(?:=[^>\\r\\n]*)?\\s*/?>')
    return set(''.join((tag.sub('', text) for text in strings))) - set('\r\n\t\u200b\ufeff')

def translated_strings():
    strings = []
    for filename, field in [('story-cells.layout.json', 'target'), ('supplementary-cells.prepared.json', 'target_wording'), ('ui-cells.prepared.json', 'target_wording')]:
        strings.extend((r[field] for r in load(ANALYSIS / filename)))
    strings.extend(load(ANALYSIS / 'display-localization-aliases.json').values())
    if (ANALYSIS / 'textasset-message-edits.json').exists():
        strings.extend((r['target'] for r in load(ANALYSIS / 'textasset-message-edits.json')))
    config = ANALYSIS / 'managed-transform-config.v5.json'
    if config.exists():
        strings.extend((r['target'] for r in load(config)['literals']))
    return strings

def required_characters():
    strings = translated_strings()
    strings.extend((r['source'] for r in load(ANALYSIS / 'serialized-ui-text-candidates.json')))
    return visible_characters(strings + [DIAGNOSTIC])

def required_chinese_characters():
    return visible_characters(translated_strings())

def bake(original, font_path, required):
    result = deepcopy(original)
    size = round(original['m_FaceInfo']['m_PointSize'])
    pad = original['m_AtlasPadding']
    atlas_size = (original['m_AtlasWidth'], original['m_AtlasHeight'])
    font = ImageFont.truetype(str(font_path), size)
    tt = TTFont(font_path)
    cmap = tt.getBestCmap()
    units = tt['head'].unitsPerEm
    wanted = sorted((ord(c) for c in required if ord(c) in cmap))
    atlas = Image.new('L', atlas_size, 0)
    glyphs, characters, rects, tiles = ([], [], [], {})
    done = {}
    x, y, rowh = (1, 1, 0)
    for cp in wanted:
        char = chr(cp)
        gid = tt.getGlyphID(cmap[cp])
        if gid not in done:
            left, top, right, bottom = font.getbbox(char, anchor='ls')
            width, height = (right - left, bottom - top)
            advance = tt['hmtx'].metrics[cmap[cp]][0] * size / units
            tw, th = (width + 2 * pad, height + 2 * pad)
            if x + tw + 1 > atlas.width:
                x, y, rowh = (1, y + rowh + 1, 0)
            if y + th >= atlas.height:
                raise ValueError(f'Atlas overflow {font_path.name}: U+{cp:04X}, {atlas_size}')
            mask = Image.new('L', (tw, th), 0)
            ImageDraw.Draw(mask).text((pad - left, pad - top), char, font=font, fill=255, anchor='ls')
            coverage = np.asarray(mask, dtype=np.float32) / 255
            inside = coverage >= 0.5
            if inside.any():
                distance = distance_transform_edt(inside) - distance_transform_edt(~inside)
                distance += np.where(inside, -0.5, 0.5)
                sdf = np.clip(0.5 + distance / (2 * (pad + 1)), 0, 1)
                tile = Image.fromarray(np.rint(sdf * 255).astype('uint8'))
            else:
                tile = Image.new('L', (tw, th), 0)
            atlas.paste(tile, (x, y))
            rect = {'m_X': x + pad, 'm_Y': atlas.height - (y + pad + height), 'm_Width': width, 'm_Height': height}
            metrics = {'m_Width': float(width), 'm_Height': float(height), 'm_HorizontalBearingX': float(left), 'm_HorizontalBearingY': float(-top), 'm_HorizontalAdvance': float(advance)}
            glyph = {'m_Index': gid, 'm_Metrics': metrics, 'm_GlyphRect': rect, 'm_Scale': 1.0, 'm_AtlasIndex': 0, 'm_ClassDefinitionType': 0}
            glyphs.append(glyph)
            done[gid] = glyph
            rects.append({'m_X': x, 'm_Y': atlas.height - y - th, 'm_Width': tw, 'm_Height': th})
            tiles[cp] = {'glyph_index': gid, 'metrics': metrics, 'sdf_sha256': sha(tile.tobytes())}
            x += tw + 1
            rowh = max(rowh, th)
        characters.append({'m_ElementType': 1, 'm_Unicode': cp, 'm_GlyphIndex': gid, 'm_Scale': 1.0})
    result['m_GlyphTable'] = glyphs
    result['m_CharacterTable'] = characters
    result['m_AtlasPopulationMode'] = 0
    result['m_AtlasTextureIndex'] = 0
    result['m_SourceFontFile'] = {'m_FileID': 0, 'm_PathID': 0}
    result['m_UsedGlyphRects'] = rects
    result['m_FreeGlyphRects'] = []
    result['m_IsMultiAtlasTexturesEnabled'] = 0
    result['m_FontFeatureTable'] = {key: [] for key in result['m_FontFeatureTable']}
    tt.close()
    return (result, atlas, tiles)

def apply_fonts(filename, objects):
    approval = load(ANALYSIS / 'font-approval.json')
    assert approval['approved']
    required = required_characters()
    chinese = required_chinese_characters()
    report = []
    changed = set()
    for (owner, pid), fontname in FONT_MAP.items():
        if owner != filename:
            continue
        obj = objects[pid]
        original = obj.read_typetree(nodes=FONT_NODE, check_read=True)
        font_path = FONTS / fontname
        assert sha(font_path) == next((r['sha256'] for r in approval['fonts'] if r['file'] == fontname))
        tt = TTFont(font_path)
        cmap = tt.getBestCmap()
        tt.close()
        missing = ''.join(sorted((c for c in chinese if ord(c) not in cmap)))
        assert not missing, (fontname, missing)
        target, atlas, tiles = bake(original, font_path, required)
        if filename == 'sharedassets0.assets' and pid == 811:
            target['m_FallbackFontAssetTable'] = []
        preview = load(ROOT / 'font_preview/font-preview-report.json')['candidate_sample_glyphs']
        if str(pid) in preview:
            for p in preview[str(pid)]['glyph_samples']:
                cp = ord(p['character'])
                if p['character'].isspace():
                    continue
                assert tiles[cp]['sdf_sha256'] == p['sample_sdf_sha256'], (pid, p['character'])
                assert tiles[cp]['metrics'] == p['metrics'], (pid, p['character'], 'metrics')
        obj.save_typetree(target, nodes=FONT_NODE)
        changed.add(pid)
        texture_id = target['m_AtlasTextures'][0]['m_PathID']
        texture = objects[texture_id].read()
        rgba = Image.new('RGBA', atlas.size, (0, 0, 0, 0))
        rgba.putalpha(atlas)
        texture.set_image(rgba, target_format=1)
        texture.save()
        changed.add(texture_id)
        report.append({'font_path_id': pid, 'texture_path_id': texture_id, 'font': fontname, 'font_sha256': sha(font_path), 'glyph_count': len(target['m_GlyphTable']), 'characters': len(target['m_CharacterTable']), 'translated_required': len(chinese), 'missing': '', 'atlas_size': list(atlas.size), 'atlas_decoded_alpha_sha256': sha(atlas.tobytes()), 'original_face_info_preserved': target['m_FaceInfo'] == original['m_FaceInfo'], 'approved_sample_identical': str(pid) in preview, 'sample_glyphs': {str(k): v for k, v in tiles.items() if chr(k) in DIAGNOSTIC}})
        print('FONT BAKED', filename, pid, fontname, len(target['m_CharacterTable']), flush=True)
    outline_map = {'sharedassets0.assets': {343: 'ChillRoundFRegular.otf', 344: 'SourceHanSansSC-Medium.otf'}, 'resources.assets': {437: 'SourceHanSansSC-Regular.otf'}}
    for pid, fontname in outline_map.get(filename, {}).items():
        font = objects[pid].read()
        font.m_FontData = (FONTS / fontname).read_bytes()
        tt = TTFont(FONTS / fontname)
        family = tt['name'].getDebugName(1)
        tt.close()
        font.m_FontNames = [family]
        font.save()
        changed.add(pid)
    if filename == 'sharedassets0.assets':
        for pid in (802, 803, 806, 807, 810, 812):
            font = objects[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            fallback = 805 if pid in (806, 807) else 811
            refs = font['m_FallbackFontAssetTable']
            if not any((p['m_FileID'] == 0 and p['m_PathID'] == fallback for p in refs)):
                refs.append({'m_FileID': 0, 'm_PathID': fallback})
            objects[pid].save_typetree(font, nodes=FONT_NODE)
            changed.add(pid)
        for pid in (345, 346, 347):
            tree = objects[pid].read_typetree()
            if {'m_FileID': 0, 'm_PathID': 344} not in tree['m_FallbackFonts']:
                tree['m_FallbackFonts'].append({'m_FileID': 0, 'm_PathID': 344})
            objects[pid].save_typetree(tree)
            changed.add(pid)
    return (changed, report)
