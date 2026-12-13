"""Small Unity-native font samples, saved/reopened before CPU comparison.

No game executable or Unity runtime is launched. The CPU SDF contour preview
uses the actual stored atlas and glyph metrics; it is not a GPU screenshot.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e88f288efb as _ptp_config
from copy import deepcopy
from pathlib import Path
import hashlib
import io
import json
import math
import sys
ROOT = Path(__file__).resolve().parent
DEPS = Path(_ptp_config.value('input_6b18d3fd9e'))
for name in ('cp313-win_amd64', 'py3-none-any'):
    sys.path.insert(0, str(DEPS / name))
sys.path.append(_ptp_config.value('input_046200139e'))
import numpy as np
from scipy.ndimage import distance_transform_edt
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
import UnityPy
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
DATA = ROOT / 'source/The_Hand_of_the_Crownbearer_Data'
FONTS = Path(_ptp_config.value('input_5b7ca951ed'))
OUT = ROOT / 'font_preview'
TEN = '冠神手王城人物世界心'
DIAGNOSTIC = TEN + '，。！？「」（）…—0123Agpy'
NODES = json.loads((ROOT / 'analysis/component-nodes.json').read_text(encoding='utf-8'))
FONT_NODE = TypeTreeNode.from_list(NODES['TMPro.TMP_FontAsset'])

def sha(data):
    return hashlib.sha256(data).hexdigest()

def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

def read_font(obj):
    return obj.read_typetree(nodes=FONT_NODE, check_read=True)

def bake_sample(original, font_path):
    """Use the original point size/padding; full fonts are deliberately not baked."""
    result = deepcopy(original)
    point = round(original['m_FaceInfo']['m_PointSize'])
    padding = original['m_AtlasPadding']
    font = ImageFont.truetype(str(font_path), point)
    tt = TTFont(font_path)
    cmap = tt.getBestCmap()
    assert all((ord(c) in cmap for c in DIAGNOSTIC))
    units = tt['head'].unitsPerEm
    atlas = Image.new('L', (1024, 512), 0)
    glyphs, characters = ([], [])
    x, y, row_height = (1, 1, 0)
    tiles = []
    for char in dict.fromkeys(DIAGNOSTIC):
        box = font.getbbox(char, anchor='ls')
        left, top, right, bottom = box
        width, height = (right - left, bottom - top)
        glyph_id = tt.getGlyphID(cmap[ord(char)])
        advance = tt['hmtx'].metrics[cmap[ord(char)]][0] * point / units
        tile_w, tile_h = (width + 2 * padding, height + 2 * padding)
        if x + tile_w + 1 > atlas.width:
            x, y, row_height = (1, y + row_height + 1, 0)
        assert y + tile_h < atlas.height
        mask = Image.new('L', (tile_w, tile_h), 0)
        ImageDraw.Draw(mask).text((padding - left, padding - top), char, font=font, fill=255, anchor='ls')
        coverage = np.asarray(mask, dtype=np.float32) / 255
        inside = coverage >= 0.5
        distance = distance_transform_edt(inside) - distance_transform_edt(~inside)
        distance += np.where(inside, -0.5, 0.5)
        sdf = np.clip(0.5 + distance / (2 * (padding + 1)), 0, 1)
        sdf_image = Image.fromarray(np.rint(sdf * 255).astype('uint8'))
        atlas.paste(sdf_image, (x, y))
        rect = {'m_X': x + padding, 'm_Y': atlas.height - (y + padding + height), 'm_Width': width, 'm_Height': height}
        metrics = {'m_Width': float(width), 'm_Height': float(height), 'm_HorizontalBearingX': float(left), 'm_HorizontalBearingY': float(-top), 'm_HorizontalAdvance': float(advance)}
        glyphs.append({'m_Index': glyph_id, 'm_Metrics': metrics, 'm_GlyphRect': rect, 'm_Scale': 1.0, 'm_AtlasIndex': 0, 'm_ClassDefinitionType': 0})
        characters.append({'m_ElementType': 1, 'm_Unicode': ord(char), 'm_GlyphIndex': glyph_id, 'm_Scale': 1.0})
        tiles.append({'character': char, 'glyph_index': glyph_id, 'metrics': metrics, 'sample_sdf_sha256': sha(sdf_image.tobytes())})
        x += tile_w + 1
        row_height = max(row_height, tile_h)
    assert len({g['m_Index'] for g in glyphs}) == len(glyphs)
    result['m_GlyphTable'] = glyphs
    result['m_CharacterTable'] = characters
    result['m_AtlasWidth'], result['m_AtlasHeight'] = atlas.size
    result['m_AtlasTextureIndex'] = 0
    result['m_AtlasPopulationMode'] = 0
    result['m_SourceFontFile'] = {'m_FileID': 0, 'm_PathID': 0}
    result['m_UsedGlyphRects'] = []
    result['m_FreeGlyphRects'] = []
    result['m_IsMultiAtlasTexturesEnabled'] = 0
    tt.close()
    return (result, atlas, tiles)

def sdf_line(tree, atlas_image, text, size, floats=None, colors=None, bold=False):
    """Read glyphs from the reopened native atlas and sample their distance field."""
    floats = floats or {}
    colors = colors or {}
    point = tree['m_FaceInfo']['m_PointSize']
    scale = size / point * tree['m_FaceInfo']['m_Scale']
    pad = tree['m_AtlasPadding']
    glyphs = {g['m_Index']: g for g in tree['m_GlyphTable']}
    chars = {g['m_Unicode']: g for g in tree['m_CharacterTable']}
    image = Image.new('RGBA', (650, 78), (0, 0, 0, 0))
    pen, baseline = (12.0, 52)
    fields = []
    ratio = floats.get('_ScaleRatioA', 1.0)
    weight = floats.get('_WeightBold' if bold else '_WeightNormal', 0) / 4
    bias = (weight + floats.get('_FaceDilate', 0)) * ratio / 2
    outline = floats.get('_OutlineWidth', 0) * ratio / 2
    face_color = colors.get('_FaceColor', {'r': 1, 'g': 1, 'b': 1, 'a': 1})
    outline_color = colors.get('_OutlineColor', {'r': 0, 'g': 0, 'b': 0, 'a': 1})
    for char in text:
        c = chars[ord(char)]
        g = glyphs[c['m_GlyphIndex']]
        r, m = (g['m_GlyphRect'], g['m_Metrics'])
        atlas = atlas_image.getchannel('A')
        box = (r['m_X'] - pad, atlas.height - r['m_Y'] - r['m_Height'] - pad, r['m_X'] + r['m_Width'] + pad, atlas.height - r['m_Y'] + pad)
        tile = atlas.crop(box)
        w = max(1, round(tile.width * scale))
        h = max(1, round(tile.height * scale))
        tile = tile.resize((w, h), Image.Resampling.BILINEAR)
        field = np.asarray(tile, dtype='float32') / 255
        gradient = floats.get('_GradientScale', pad + 1)
        transition = max(0.004, 1.0 / (2 * gradient * scale))
        a_outer = np.clip((field - (0.5 - bias - outline)) / transition + 0.5, 0, 1)
        a_face = np.clip((field - (0.5 - bias + outline)) / transition + 0.5, 0, 1)
        rgba = np.zeros((h, w, 4), dtype='uint8')
        for channel, key in enumerate('rgb'):
            color = outline_color[key] * (1 - a_face) + face_color[key] * a_face
            rgba[:, :, channel] = np.rint(color * 255)
        rgba[:, :, 3] = np.rint(a_outer * 255)
        x = round(pen + (m['m_HorizontalBearingX'] - pad) * scale)
        y = round(baseline - (m['m_HorizontalBearingY'] + pad) * scale)
        image.alpha_composite(Image.fromarray(rgba), (x, y))
        pen += m['m_HorizontalAdvance'] * scale * c['m_Scale'] * g['m_Scale']
        fields.append({'character': char, 'glyph': g, 'atlas_crop_sha256': sha(atlas.crop(box).tobytes())})
    return (image, fields)

def dynamic_line(font_data, size=30):
    image = Image.new('RGBA', (650, 78), (0, 0, 0, 0))
    mask = Image.new('L', image.size, 0)
    font = ImageFont.truetype(io.BytesIO(font_data), size)
    ImageDraw.Draw(mask).text((12, 52), TEN, font=font, fill=255, anchor='ls', spacing=0)
    shadow = Image.new('RGBA', image.size, (0, 0, 0, 0))
    for i in range(16):
        dx, dy = (round(math.cos(i * 2 * math.pi / 16)), round(math.sin(i * 2 * math.pi / 16)))
        layer = Image.new('RGBA', image.size, (0, 0, 0, 128))
        layer.putalpha(mask.point(lambda value: round(value * 0.5)))
        shadow.alpha_composite(layer, (dx, dy))
    fill = Image.new('RGBA', image.size, 'white')
    fill.putalpha(mask)
    shadow.alpha_composite(fill)
    return shadow

def main():
    OUT.mkdir(exist_ok=True)
    assert len(TEN) == 10
    env = UnityPy.load(str(DATA / 'sharedassets0.assets'))
    objs = {o.path_id: o for o in env.objects}
    source_trees = {i: read_font(objs[i]) for i in (804, 805, 809, 811)}
    atlases = {i: objs[source_trees[i]['m_AtlasTextures'][0]['m_PathID']].read().image.copy() for i in source_trees}
    original_dynamic = bytes(objs[343].read().m_FontData)
    candidates = {804: 'ChillRoundFRegular.otf', 805: 'SourceHanSerifSC-ExtraLight.otf', 809: 'SourceHanSansSC-Medium.otf', 811: 'SourceHanSansSC-Regular.otf'}
    sample_report = {}
    for pid, file in candidates.items():
        tree, atlas, tiles = bake_sample(source_trees[pid], FONTS / file)
        objs[pid].save_typetree(tree, nodes=FONT_NODE)
        texture = objs[tree['m_AtlasTextures'][0]['m_PathID']].read()
        rgba = Image.new('RGBA', atlas.size, (0, 0, 0, 0))
        rgba.putalpha(atlas)
        texture.set_image(rgba, target_format=1)
        texture.save()
        sample_report[str(pid)] = {'candidate': file, 'glyph_samples': tiles, 'sample_count': len(tiles), 'native_point_size': tree['m_FaceInfo']['m_PointSize'], 'native_padding': tree['m_AtlasPadding']}
    font = objs[343].read()
    font.m_FontData = (FONTS / 'ChillRoundFRegular.otf').read_bytes()
    font.m_FontNames = ['寒蝉全圆体']
    font.save()
    sample = OUT / 'font-sample.sharedassets0.assets'
    assert not sample.exists(), 'Keep previous preview candidates'
    sample.write_bytes(next(iter(env.assets)).save())
    reopened = UnityPy.load(str(sample))
    actual = {o.path_id: o for o in reopened.objects}
    assert bytes(actual[343].read().m_FontData) == (FONTS / 'ChillRoundFRegular.otf').read_bytes()
    for pid in candidates:
        tree = read_font(actual[pid])
        tex = actual[tree['m_AtlasTextures'][0]['m_PathID']].read()
        assert len(tree['m_CharacterTable']) == len(set(DIAGNOSTIC))
        assert tree['m_FaceInfo'] == source_trees[pid]['m_FaceInfo']
        sample_report[str(pid)]['reopened_raw_sha256'] = sha(actual[pid].get_raw_data())
        sample_report[str(pid)]['reopened_atlas_sha256'] = sha(bytes(tex.image_data))
    inv = json.loads((ROOT / 'analysis/unity-inventory.json').read_text(encoding='utf-8'))
    materials = {o['path_id']: o for f in inv if f['file'] == 'sharedassets0.assets' for o in f['objects'] if o['type'] == 'Material'}
    rows = [('A 正文 / 30px', '原版 Mamelon 5 Hi Regular', '候选 寒蝉全圆体 Regular 400', None, None), ('B 圆体界面 / 24px', '原版 Mamelon SDF', '候选 寒蝉全圆体 Regular 400', 804, 6), ('C 黑体界面 / 24px', '原版 07LogoTypeGothic7 SDF', '候选 思源黑体 Medium 500', 809, 29), ('D 细衬线界面 / 24px', '原版 Noto Serif JP ExtraLight SDF', '候选 思源宋体 ExtraLight 250', 805, 25), ('E 辅助/回退黑体 / 24px', '原版 Noto Sans JP SDF', '候选 思源黑体 Regular 400', 811, 27)]
    label = ImageFont.truetype(str(FONTS / 'SourceHanSansSC-Regular.otf'), 20)
    small = ImageFont.truetype(str(FONTS / 'SourceHanSansSC-Regular.otf'), 16)
    image = Image.new('RGB', (1120, 1190), '#f3f1ed')
    draw = ImageDraw.Draw(image)
    draw.text((24, 16), '冠を持つ神の手 Unity版 · 游戏实际字体十字对照', font=label, fill='#1c2228')
    draw.text((24, 49), '同样十字：冠 神 手 王 城 人 物 世 界 心。所有行按原控件字号与共同基线，不按单字墨迹居中。', font=small, fill='#48535f')
    draw.text((24, 75), '原版来自游戏内轮廓字体 / 原始SDF图集；候选写入样本Unity资源、重开后渲染。', font=small, fill='#48535f')
    draw.text((24, 101), '这是CPU字体资源预览，不是游戏截图；描边与SDF着色为依据原组件/材质参数的CPU近似。', font=small, fill='#7a5247')
    comparisons = []
    for i, (name, source_label, candidate_label, pid, mat) in enumerate(rows):
        y = 150 + i * 205
        draw.text((24, y), name, font=label, fill='#1b2935')
        draw.rounded_rectangle((22, y + 34, 1098, y + 190), 8, fill='#272b32')
        draw.text((37, y + 53), source_label, font=small, fill='#ced4dc')
        draw.text((37, y + 124), candidate_label, font=small, fill='#ced4dc')
        if pid is None:
            original_line = dynamic_line(original_dynamic)
            candidate_line = dynamic_line(bytes(actual[343].read().m_FontData))
            source_fields, target_fields = ([], [])
        else:
            props = materials[mat]['properties']
            floats, colors = (dict(props['m_Floats']), dict(props['m_Colors']))
            original_line, source_fields = sdf_line(source_trees[pid], atlases[pid], TEN, 24, floats, colors)
            target_tree = read_font(actual[pid])
            target_atlas = actual[target_tree['m_AtlasTextures'][0]['m_PathID']].read().image
            candidate_line, target_fields = sdf_line(target_tree, target_atlas, TEN, 24, floats, colors)
        image.paste(original_line, (420, y + 30), original_line)
        image.paste(candidate_line, (420, y + 102), candidate_line)
        comparisons.append({'label': name, 'source_label': source_label, 'candidate_label': candidate_label, 'sample_text': TEN, 'source_glyphs': source_fields, 'candidate_glyphs': target_fields})
    image.save(OUT / 'font-comparison-native.png')
    image.resize((2240, 2380), Image.Resampling.NEAREST).save(OUT / 'font-comparison-2x.png')
    required = set((ROOT / 'analysis/translation-required-characters.preflight.txt').read_text(encoding='utf-8'))
    coverage = []
    for filename in sorted(set(candidates.values())):
        tt = TTFont(FONTS / filename)
        cmap = tt.getBestCmap()
        missing = ''.join(sorted(required - set(map(chr, cmap))))
        coverage.append({'file': filename, 'required': len(required), 'missing': missing, 'weight': tt['OS/2'].usWeightClass, 'sha256': sha((FONTS / filename).read_bytes())})
        assert not missing, (filename, missing)
    report = {'sample_text': TEN, 'sample_count': 10, 'sample_assets': str(sample), 'sample_assets_sha256': sha(sample.read_bytes()), 'candidate_sample_glyphs': sample_report, 'comparisons': comparisons, 'coverage': coverage, 'coverage_scope': 'All current database-matched dialogue/options/lore translations after one independently justified Thai-intrusion correction. Supplementary UI translations still require a final recheck.', 'all_current_translation_characters_covered': True, 'full_game_coverage_final': False, 'font_approval_pending': True, 'runtime_tested': False, 'preview_is_game_screenshot': False, 'limitations': 'SDF contours and native metadata are read from actual assets. GPU filtering, hinting and derivative antialiasing are not runtime-tested.'}
    dump('font-preview-report.json', report)
    print(json.dumps({'preview': str(OUT / 'font-comparison-native.png'), 'coverage': coverage, 'sample_asset_bytes': sample.stat().st_size, 'approval_pending': True}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
