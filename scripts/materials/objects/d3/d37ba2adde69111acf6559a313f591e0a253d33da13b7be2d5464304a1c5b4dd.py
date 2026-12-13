"""Append only 僕 to existing approved TMP atlases, preserving prior pixels."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project_common import *
from build_first_person_fix import STAGE as INPUT, REVISION, FILES, LABELS
from build_fonts import FONT_MAP, FONT_NODE, bake
from copy import deepcopy
import shutil
import UnityPy
from PIL import Image
from fontTools.ttLib import TTFont
STAGE = ROOT / 'build/candidate-v14-first-person-glyph/The_Hand_of_the_Crownbearer_Data'

def intersects(a, b):
    return a['m_X'] < b['m_X'] + b['m_Width'] and b['m_X'] < a['m_X'] + a['m_Width'] and (a['m_Y'] < b['m_Y'] + b['m_Height']) and (b['m_Y'] < a['m_Y'] + a['m_Height'])

def main():
    assert not STAGE.exists()
    STAGE.mkdir(parents=True)
    shutil.copytree(INPUT / 'Managed', STAGE / 'Managed')
    shutil.copy2(INPUT / 'level0', STAGE / 'level0')
    reports = []
    for filename in ('sharedassets0.assets', 'resources.assets'):
        env = UnityPy.load(str(INPUT / filename))
        objects = {o.path_id: o for o in env.objects}
        for (owner, pid), name in FONT_MAP.items():
            if owner != filename:
                continue
            original = objects[pid].read_typetree(nodes=FONT_NODE, check_read=True)
            existing = {row['m_Unicode'] for row in original['m_CharacterTable']}
            missing = set(''.join(LABELS.values())) - {chr(cp) for cp in existing}
            assert missing == {'僕'}
            path = FONTS / name
            approval = load(ANALYSIS / 'font-approval.json')
            assert sha(path) == next((r['sha256'] for r in approval['fonts'] if r['file'] == name))
            tt = TTFont(path)
            assert ord('僕') in tt.getBestCmap()
            tt.close()
            one, image, tiles = bake(original, path, {'僕'})
            assert len(one['m_GlyphTable']) == len(one['m_CharacterTable']) == 1
            glyph, char = (deepcopy(one['m_GlyphTable'][0]), deepcopy(one['m_CharacterTable'][0]))
            assert glyph['m_Index'] not in {row['m_Index'] for row in original['m_GlyphTable']}
            old_rect = one['m_UsedGlyphRects'][0]
            top = image.height - old_rect['m_Y'] - old_rect['m_Height']
            tile = image.crop((old_rect['m_X'], top, old_rect['m_X'] + old_rect['m_Width'], top + old_rect['m_Height']))
            used = {**old_rect, 'm_X': 1, 'm_Y': 1}
            assert not any((intersects(used, r) for r in original['m_UsedGlyphRects']))
            glyph['m_GlyphRect']['m_X'] += used['m_X'] - old_rect['m_X']
            glyph['m_GlyphRect']['m_Y'] += used['m_Y'] - old_rect['m_Y']
            font = deepcopy(original)
            font['m_CharacterTable'].append(char)
            font['m_GlyphTable'].append(glyph)
            font['m_UsedGlyphRects'].append(used)
            texture_id = original['m_AtlasTextures'][0]['m_PathID']
            assert original['m_AtlasTextures'][0]['m_FileID'] == 0
            texture = objects[texture_id].read()
            rgba = texture.image.convert('RGBA')
            alpha = rgba.getchannel('A')
            destination_top = alpha.height - used['m_Y'] - used['m_Height']
            bbox = (used['m_X'], destination_top, used['m_X'] + used['m_Width'], destination_top + used['m_Height'])
            assert alpha.crop(bbox).getextrema() == (0, 0)
            before_hash = sha(alpha.tobytes())
            alpha.paste(tile, (bbox[0], bbox[1]))
            rgba.putalpha(alpha)
            texture.set_image(rgba, target_format=1)
            texture.save()
            objects[pid].save_typetree(font, nodes=FONT_NODE)
            reports.append({'asset': filename, 'font_path_id': pid, 'texture_path_id': texture_id, 'font_file': name, 'font_sha256': sha(path), 'codepoint_added': 'U+50D5', 'character': '僕', 'new_character': char, 'new_glyph': glyph, 'new_used_rect': used, 'top_left_pixel_rect': list(bbox), 'glyph_tile_sha256': sha(tile.tobytes()), 'before_decoded_alpha_sha256': before_hash, 'after_decoded_alpha_sha256': sha(alpha.tobytes()), 'atlas_dimensions_preserved': list(alpha.size), 'previous_glyphs_and_pixels_preserved': True})
        (STAGE / filename).write_bytes(next(iter(env.assets)).save())
        print('Sparse glyph append saved', filename, flush=True)
    write(REVISION / 'sparse-glyph-fill.v14.json', {'input': str(INPUT), 'stage': str(STAGE), 'fonts': reports, 'runtime_tested': False, 'added_codepoints': ['U+50D5']})
    progress('原文标注所需僕字已按原字体追加', ['在五份现用TMP字库的已证实空白尾部追加僕，使用同一批准字体、原始字号/描边/SDF算法。', '纹理尺寸、既有字形表项和图集其他区域保持，正文/选项控制流保留；继续保存后像素掩码及全选项回读验证。'])
if __name__ == '__main__':
    main()
