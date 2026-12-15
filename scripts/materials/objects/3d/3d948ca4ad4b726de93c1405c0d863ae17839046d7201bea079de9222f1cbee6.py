"""sideA v1.0.1 ten-glyph source-atlas versus target-atlas preview only."""
import _ptp_source_config_dd3699d310 as _ptp_config
from pathlib import Path
import hashlib, json, math, struct, sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT
from inventory import font as read_font, string as aligned_string
import numpy as np
from scipy.ndimage import distance_transform_edt
from PIL import Image, ImageDraw, ImageFont
import UnityPy
DATA = ROOT / 'romfs_v101/Data'
OUT = ROOT / 'preview'
FONT_ROOT = ROOT.parent / 'resources/fonts'
CHARS = '人心日月山水花語夢風'
LATIN = 'BLACKISHOU'
POINT = 30
SCALE = 8
PAD = 5
CELL = 64

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def sample_original(atlas, g, padding):
    x, y, w, h = g['rect']
    assert x >= padding and y >= padding and (x + w + padding <= atlas.width) and (y + h + padding <= atlas.height)
    crop = atlas.crop((x - padding, atlas.height - y - h - padding, x + w + padding, atlas.height - y + padding))
    assert crop.getextrema()[1] > 128
    return (crop, g['left'] - padding, -g['top'] - padding, g['advance'])

def target_sample(font, char):
    x0, y0, x1, y1 = font.getbbox(char, anchor='ls')
    left = math.floor(x0 / SCALE) - PAD
    top = math.floor(y0 / SCALE) - PAD
    w = math.ceil(x1 / SCALE) + PAD - left
    h = math.ceil(y1 / SCALE) + PAD - top
    mask = Image.new('L', (w * SCALE, h * SCALE))
    ImageDraw.Draw(mask).text((-left * SCALE, -top * SCALE), char, font=font, fill=255, anchor='ls')
    on = np.asarray(mask) >= 128
    assert on.any() and (not (on[0].any() or on[-1].any() or on[:, 0].any() or on[:, -1].any()))
    distance = (distance_transform_edt(on) - distance_transform_edt(~on)) / SCALE
    enc = Image.fromarray(np.uint8(np.clip((0.5 + distance / 4) * 255, 0, 255))).resize((w, h), Image.Resampling.BILINEAR)
    return (enc, left, top, float(font.getlength(char) / SCALE))

def color(values):
    return tuple((round(255 * min(1, max(0, values.get(c, 1)))) for c in 'rgba'))

def shade(sample, size, material, extra_bold=0.0, min_stroke=0.0):
    sdf, left, top, advance = sample
    ratio = size / POINT
    sdf = sdf.resize((max(1, round(sdf.width * ratio)), max(1, round(sdf.height * ratio))), Image.Resampling.BILINEAR)
    levels = np.asarray(sdf, dtype=np.float32)
    distance = (levels / 255 - 0.5) * material['gradient']
    dilate = material['dilate'] + extra_bold
    stroke = max(material['stroke'], min_stroke)
    smoothing = max(ratio, 0.5 / max(0.1, material['gradient'] * 0.5 - dilate - stroke * 0.5 - 0.02))
    face = np.uint8(np.clip((distance + dilate - stroke * 0.5) * smoothing + 0.5, 0, 1) * 255)
    outer = np.uint8(np.clip((distance + dilate + stroke * 0.5) * smoothing + 0.5, 0, 1) * 255)
    assert not np.any(outer[levels == 0])
    bottom = Image.new('RGBA', sdf.size, material['outline'])
    bottom.putalpha(Image.fromarray(np.uint8(outer.astype(np.float32) * material['outline'][3] / 255)))
    upper = Image.new('RGBA', sdf.size, material['face'])
    upper.putalpha(Image.fromarray(np.uint8(face.astype(np.float32) * material['face'][3] / 255)))
    bottom.alpha_composite(upper)
    return (bottom, round((left - advance * 0.5) * ratio), round(top * ratio))

def component(obj, font_id, material_id):
    raw = obj.get_raw_data()
    head = obj.parse_monobehaviour_head()
    assert head.m_Script.deref_parse_as_object().m_ClassName == 'TextMeshProUGUI'
    text, p = aligned_string(raw, 88)
    fid, pid, mid, mpid = struct.unpack_from('<iqiq', raw, p + 4)
    assert obj.assets_file.externals[fid - 1].name == 'resources.assets'
    assert pid == font_id and mpid == material_id and (fid == mid)
    size, base, weight, auto, lo, hi = struct.unpack_from('<ffIIff', raw, p + 192)
    assert size == base and auto in (0, 1) and (weight == 400)
    return dict(path_id=obj.path_id, game_object=head.m_GameObject.deref_parse_as_object().m_Name, size=size, base=base, weight=weight, auto=bool(auto), min=lo, max=hi, source_raw_sha256=sha(raw), serialized_font=[fid, pid], serialized_material=[mid, mpid], size_offset=p + 192)

def catalog_identity(env, faces):
    catalog = json.loads((ROOT / 'catalog_resource_providers.json').read_text('utf8'))
    legacy = catalog['UnityEngine.ResourceManagement.ResourceProviders.LegacyResourcesProvider']
    rows = [r for r in legacy if r['type'] == 'TMPro.TMP_FontAsset']
    assert len(rows) == 7 and all((r['row'][2] == -1 for r in rows))
    manager = UnityPy.load(str(DATA / 'globalgamemanagers'))
    rm = next((o for o in manager.objects if o.type.name == 'ResourceManager'))
    mapping = rm.read_typetree()['m_Container']
    resource_external, = [i + 1 for i, e in enumerate(manager.file.externals) if e.name == 'resources.assets']
    out = []
    for row in rows:
        path = row['id'].lower()
        matching = [p for name, p in mapping if name == path and p['m_FileID'] == resource_external and (p['m_PathID'] in faces)]
        assert len(matching) == 1, (path, matching)
        out.append(dict(path=row['id'], font_id=matching[0]['m_PathID'], provider='LegacyResourcesProvider', dependency=-1, consumer='Resources path -> globalgamemanagers ResourceManager -> resources.assets'))
    return out

def main():
    OUT.mkdir(exist_ok=True)
    env = UnityPy.load(str(DATA / 'resources.assets'))
    obs = {o.path_id: o for o in env.objects}
    faces = {i: read_font(obs[i]) for i in (63, 64, 65, 66, 67, 68, 72)}
    assert faces[63]['fallbacks'] == [(0, 67), (0, 66)] and faces[64]['fallbacks'] == [(0, 68), (0, 66)]
    alphas = {i: obs[f['texture_id']].read().image.convert('RGBA').getchannel('A') for i, f in faces.items()}
    scenes = {name: {o.path_id: o for o in UnityPy.load(str(DATA / name)).objects} for name in ('level1', 'sharedassets1.assets')}
    profiles = [('普通对白', 63, 67, 8, ('level1', 1119), 'Medium', CHARS), ('选项', 63, 67, 7, ('sharedassets1.assets', 3943), 'Medium', CHARS), ('姓名输入', 63, 67, 9, ('level1', 1175), 'Medium', CHARS), ('圆体弹窗', 64, 68, 3, ('sharedassets1.assets', 3249), 'Regular', CHARS), ('系统对话框', 67, 67, 4, ('level1', 1149), 'Medium', CHARS), ('设置按钮', 72, 72, 1, ('sharedassets1.assets', 3210), 'Regular', CHARS), ('圆体回退字库', 68, 68, 21, None, 'Regular', CHARS), ('标题按键提示', 65, 65, 10, ('level1', 1123), 'Light', LATIN)]
    weights = {w: ImageFont.truetype(str(FONT_ROOT / f'LXGWWenKai-{w}.ttf'), POINT * SCALE) for w in ('Light', 'Regular', 'Medium')}
    alphabets = {w: set() for w in weights}
    for _, _, _, _, _, w, chars in profiles:
        alphabets[w].update(chars)
    atlas = Image.new('L', (10 * CELL, 3 * CELL))
    glyph_map = {}
    for row, (weight, font) in enumerate(weights.items()):
        chars = ''.join(sorted(alphabets[weight]))
        assert len(chars) == 10
        for col, char in enumerate(chars):
            tile, l, t, advance = target_sample(font, char)
            assert tile.width < CELL and tile.height < CELL
            x, y = (col * CELL, row * CELL)
            atlas.paste(tile, (x, y))
            glyph_map[weight, char] = dict(rect=[x, y, x + tile.width, y + tile.height], left=l, top=t, advance=advance)
    atlas_path = OUT / 'sideA_霞鹜文楷十字样本SDF.png'
    atlas.save(atlas_path)
    atlas = Image.open(atlas_path).convert('L')
    msyh = _ptp_config.value('input_1936cf24f9')
    title_font = ImageFont.truetype(msyh, 25)
    note_font = ImageFont.truetype(msyh, 13)
    label_font = ImageFont.truetype(msyh, 16)
    small = ImageFont.truetype(msyh, 12)
    left = 325
    cell = 81
    line = 87
    top = 113
    width = left + cell * 10 + 20
    height = top + len(profiles) * 2 * line + 38
    canvas = Image.new('RGB', (width, height), '#eef0f4')
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 12), 'Blackish House sideA→ -Retour-  |  十字字体对照', font=title_font, fill='#172336')
    draw.text((21, 53), '上行为游戏原字库实际字形，下行为霞鹜文楷样本图集回读。按各组件原字号、同一基线绘制。', font=note_font, fill='#344b60')
    draw.text((21, 77), '原 IBM 主字库仅存 1 字：日文字形实际取自 Zen Kaku / Zen Maru 回退图集。不是游戏截图。', font=note_font, fill='#344b60')
    records = []
    for index, (label, primary_id, actual_id, material_id, comp, weight, chars) in enumerate(profiles):
        primary = faces[primary_id]
        actual = faces[actual_id]
        mat = obs[material_id].read_typetree()
        props = mat['m_SavedProperties']
        fl = dict(props['m_Floats'])
        co = dict(props['m_Colors'])
        assert dict(props['m_TexEnvs'])['_MainTex']['m_Texture'] == dict(m_FileID=0, m_PathID=primary['texture_id'])
        grad = fl['_GradientScale']
        ratio = fl['_ScaleRatioA']
        assert grad == 4
        material = dict(gradient=grad, dilate=fl['_FaceDilate'] * ratio * grad * 0.5, stroke=fl['_OutlineWidth'] * ratio * grad, face=color(co['_FaceColor']), outline=color(co['_OutlineColor']))
        consumer = component(scenes[comp[0]][comp[1]], primary_id, material_id) if comp else None
        size = consumer['size'] if consumer else POINT
        stroke = max(material['stroke'], 0.58)
        bold = {'Light': 0.14, 'Regular': 0.28, 'Medium': 0.27}[weight] + (stroke - material['stroke']) * 0.5
        y = top + index * line * 2
        draw.rounded_rectangle((10, y, width - 10, y + line * 2 - 5), radius=7, fill='white')
        draw.text((20, y + 9), f'{label}  ·  {size:g}' + ('（采样字号）' if comp is None else ''), font=label_font, fill='#172336')
        if primary_id != actual_id:
            desc = f"原：{actual['family']}（{primary_id} → {actual_id} 回退）"
        else:
            desc = f"原：{actual['family']} {actual['style']}"
        draw.text((20, y + 39), desc, font=small, fill='#38495a')
        draw.text((20, y + line + 12), f'新：霞鹜文楷 {weight}', font=label_font, fill='#125a5c')
        draw.text((20, y + line + 42), '保留原字号、基线  ·  轻加粗 / 描边', font=small, fill='#536575')
        glyph_records = []
        for col, char in enumerate(chars):
            assert char in actual['chars'], (actual_id, char)
            original = sample_original(alphas[actual_id], actual['chars'][char], actual['padding'])
            target = glyph_map[weight, char]
            candidate = (atlas.crop(target['rect']), target['left'], target['top'], target['advance'])
            for variant, (sample, b, s) in enumerate(((original, 0, 0), (candidate, bold, stroke))):
                x = left + col * cell
                row_y = y + 4 + variant * line
                draw.rectangle((x, row_y, x + cell - 2, row_y + line - 10), fill='#5f7081' if material_id == 7 else '#354352')
                baseline = row_y + round((line - 10 - size * (actual['face']['ascent'] - actual['face']['descent']) / POINT) * 0.5 + size * actual['face']['ascent'] / POINT)
                image, dx, dy = shade(sample, size, material, b, s)
                dst = (x + cell // 2 + dx, baseline + dy)
                assert dst[0] >= x and dst[1] >= row_y and (dst[0] + image.width <= x + cell) and (dst[1] + image.height <= row_y + line - 8), (label, char, dst, image.size)
                canvas.paste(image, dst, image)
            glyph_records.append(dict(character=char, source='sideA v1.0.1 native SDF atlas', original_glyph_sha256=sha(original[0].tobytes()), candidate_glyph_sha256=sha(candidate[0].tobytes()), candidate_atlas_rect=target['rect'], original_metrics=actual['chars'][char], candidate_metrics=target))
        records.append(dict(use=label, primary_font_id=primary_id, actual_glyph_font_id=actual_id, primary_font_name=primary['name'], actual_font_name=actual['name'], actual_atlas=actual['texture_id'], primary_fallbacks=primary['fallbacks'], material_id=material_id, material_name=mat['m_Name'], material_values=material, component_file=comp[0] if comp else None, component=consumer, point_size=size, target_weight=weight, preview_bold_at_30=bold, preview_stroke_at_30=stroke, glyphs=glyph_records))
    draw.text((21, height - 26), 'Switch v1.0.1  ·  本地字库读回预览  ·  实际 GPU 渲染仍需以游戏画面为准', font=small, fill='#48596b')
    path = OUT / 'Blackish_House_sideA_十字字体对照.png'
    canvas.save(path, optimize=True)
    evidence = dict(status='preview_only_waiting_user_confirmation', game_version='1.0.1', runtime_tested=False, patch_built=False, full_font_built=False, original_all_from_native_atlas=True, comparison_sha256=sha(path.read_bytes()), target_atlas_sha256=sha(atlas_path.read_bytes()), original_resources_sha256=sha((DATA / 'resources.assets').read_bytes()), sample_atlas=str(atlas_path), profiles=records, resource_provider_evidence=catalog_identity(env, faces), font_sources=[dict(weight=w, path=str(FONT_ROOT / f'LXGWWenKai-{w}.ttf'), sha256=sha((FONT_ROOT / f'LXGWWenKai-{w}.ttf').read_bytes())) for w in weights])
    (OUT / 'font_preview_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(path, canvas.size, 'profiles', len(records), 'glyph pairs', sum((len(r['glyphs']) for r in records)))
if __name__ == '__main__':
    main()
