"""Render ten-glyph comparisons from the v1.0.2 font resources and sample atlases."""
import _ptp_source_config_62ffe8f04c as _ptp_config
import hashlib
import io
import json
import math
import struct
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT
import UnityPy
DATA = ROOT / 'romfs_v102/Data'
OUT = ROOT / 'preview'
FONTS = ROOT.parent / 'resources/fonts'
CHARS = '人心日月山水花語夢風'
LATIN = 'ABGKMSW258'
POINT = 30
PAD = 5
SCALE = 8
CELL = 60

def aligned_string(data, offset):
    n, = struct.unpack_from('<I', data, offset)
    start = offset + 4
    assert start + n <= len(data)
    return (data[start:start + n].decode('utf-8'), start + n + 3 & ~3)

def read_font(obj):
    raw = obj.get_raw_data()
    name, p = aligned_string(raw, 28)
    version, p = aligned_string(raw, p)
    assert version == '1.1.0'
    family, p = aligned_string(raw, p + 4)
    style, p = aligned_string(raw, p)
    point, scale, upem = struct.unpack_from('<ffI', raw, p)
    line, asc, cap, mid, baseline, desc = struct.unpack_from('<6f', raw, p + 12)
    material_ref = struct.unpack_from('<IQ', raw, p + 72)
    assert point == POINT and scale == 1 and (0 < upem <= 4096) and (baseline == 0)
    assert material_ref[0] == 0
    _, p = aligned_string(raw, p + 84)
    _, p = aligned_string(raw, p + 4)
    mode, sampling, padding = struct.unpack_from('<III', raw, p + 4)
    assert mode in (0, 1) and sampling == POINT and (padding == 3)
    _, p = aligned_string(raw, p + 36)
    p += 48
    n, = struct.unpack_from('<I', raw, p)
    assert n <= 10000
    glyphs = {}
    p += 4
    for _ in range(n):
        i, w, h, bx, by, adv, x, y, rw, rh, gs, atlas, cls = struct.unpack_from('<I5f4if2i', raw, p)
        assert i not in glyphs and gs == 1 and (atlas == 0) and (0 <= rw <= 60) and (0 <= rh <= 60)
        glyphs[i] = dict(left=bx, top=by, advance=adv, rect=(x, y, rw, rh))
        p += 52
    m, = struct.unpack_from('<I', raw, p)
    p += 4
    assert m <= 10000
    chars = {}
    for _ in range(m):
        kind, u, g, scale = struct.unpack_from('<IIIf', raw, p)
        assert kind == 1 and g in glyphs and (scale == 1) and (chr(u) not in chars)
        chars[chr(u)] = glyphs[g]
        p += 16
    count, file_id, texture_id = struct.unpack_from('<IIQ', raw, p)
    assert count == 1 and file_id == 0
    return dict(id=obj.path_id, name=name, family=family, style=style, material_id=material_ref[1], face=dict(size=point, ascent=asc, descent=desc, line=line), chars=chars, texture_id=texture_id, mode=mode, padding=padding)

def read_component(obj, expected_font, expected_material):
    b = obj.get_raw_data()
    h = obj.parse_monobehaviour_head()
    assert h.m_Script.deref_parse_as_object().m_ClassName == 'TextMeshProUGUI'
    text, p = aligned_string(b, 88)
    fid, pid, mid, mpid = struct.unpack_from('<iqiq', b, p + 4)
    external = obj.assets_file.externals[fid - 1].name
    assert fid == mid and external == 'resources.assets' and (pid == expected_font) and (mpid == expected_material)
    rgba = struct.unpack_from('<4f', b, p + 108)
    size, base, weight, auto, lo, hi = struct.unpack_from('<ffIIff', b, p + 192)
    assert size == base and 11 <= size <= 80 and (auto in (0, 1)) and (weight in (100, 200, 300, 400, 500, 600, 700, 800, 900))
    return dict(path_id=obj.path_id, text_size=size, auto=bool(auto), weight=weight, color=rgba, game_object=h.m_GameObject.deref_parse_as_object().m_Name)

def vector_color(values):
    return tuple((round(255 * min(1, max(0, values.get(c, 1)))) for c in 'rgba'))

def atlas_glyph(atlas, metrics, padding):
    x, y, w, h = metrics['rect']
    assert x >= padding and y >= padding and (x + w + padding <= atlas.width) and (y + h + padding <= atlas.height)
    assert w and h
    sdf = atlas.crop((x - padding, atlas.height - y - h - padding, x + w + padding, atlas.height - y + padding))
    assert sdf.getextrema()[1] > 128
    return (sdf, metrics['left'] - padding, -metrics['top'] - padding, metrics['advance'])

def raster_glyph(font, char):
    """Return an encoded SDF tile, bearings and advance at the native sampling size."""
    x0, y0, x1, y1 = font.getbbox(char, anchor='ls')
    left = math.floor(x0 / SCALE) - PAD
    top = math.floor(y0 / SCALE) - PAD
    w = math.ceil(x1 / SCALE) + PAD - left
    h = math.ceil(y1 / SCALE) + PAD - top
    mask = Image.new('L', (w * SCALE, h * SCALE))
    ImageDraw.Draw(mask).text((-left * SCALE, -top * SCALE), char, font=font, fill=255, anchor='ls')
    on = np.asarray(mask) >= 128
    assert on.any() and (not (on[0].any() or on[-1].any() or on[:, 0].any() or on[:, -1].any()))
    d = (distance_transform_edt(on) - distance_transform_edt(~on)) / SCALE
    enc = Image.fromarray(np.uint8(np.clip((0.5 + d / 4) * 255, 0, 255))).resize((w, h), Image.Resampling.BILINEAR)
    return (enc, left, top, font.getlength(char) / SCALE)

def shade(sample, size, material, extra_bold=0.0, min_stroke=0.0):
    sdf, l, t, adv = sample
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
    face_color, outline_color = (material['face'], material['outline'])
    bottom = Image.new('RGBA', sdf.size, outline_color)
    bottom.putalpha(Image.fromarray(np.uint8(outer.astype(np.float32) * outline_color[3] / 255)))
    top = Image.new('RGBA', sdf.size, face_color)
    top.putalpha(Image.fromarray(np.uint8(face.astype(np.float32) * face_color[3] / 255)))
    bottom.alpha_composite(top)
    return (bottom, round((l - adv * 0.5) * ratio), round(t * ratio))

def hash_bytes(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    OUT.mkdir(exist_ok=True)
    re = UnityPy.load(str(DATA / 'resources.assets'))
    obs = {o.path_id: o for o in re.objects}
    scenes = {f: UnityPy.load(str(DATA / f)) for f in ('level1', 'sharedassets1.assets')}
    scene_objects = {f: {o.path_id: o for o in env.objects} for f, env in scenes.items()}
    for env in (re, *scenes.values()):
        assert all((o.version.major == 6000 for o in env.objects))
    profiles = [('普通对白', 66, 8, ('level1', 1557), 'Medium', CHARS), ('选项', 66, 7, ('sharedassets1.assets', 4340), 'Medium', CHARS), ('姓名输入', 66, 10, ('level1', 1632), 'Medium', CHARS), ('圆体弹窗', 67, 3, ('sharedassets1.assets', 3597), 'Regular', CHARS), ('系统对话框', 70, 4, ('level1', 1599), 'Medium', CHARS), ('设置按钮', 75, 1, ('sharedassets1.assets', 3557), 'Regular', CHARS), ('Zen Maru 字库样本', 71, 22, None, 'Regular', CHARS), ('标题按键提示', 68, 11, ('level1', 1567), 'Light', LATIN)]
    faces = {i: read_font(obs[i]) for i in (66, 67, 68, 70, 71, 75)}
    assert {i: face['texture_id'] for i, face in faces.items()} == {66: 33, 67: 34, 68: 23, 70: 30, 71: 29, 75: 31}
    alphas = {i: obs[f['texture_id']].read().image.convert('RGBA').getchannel('A') for i, f in faces.items()}
    ibm = bytes(obs[63].read().m_FontData)
    dynamic = ImageFont.truetype(io.BytesIO(ibm), POINT * SCALE)
    weight_fonts = {w: ImageFont.truetype(str(FONTS / f'LXGWWenKai-{w}.ttf'), POINT * SCALE) for w in ('Light', 'Regular', 'Medium')}
    candidate = Image.new('L', (CELL * 10, CELL * len(weight_fonts)))
    mapping = {}
    for row, (weight, font) in enumerate(weight_fonts.items()):
        alphabet = LATIN if weight == 'Light' else CHARS
        for col, char in enumerate(alphabet):
            img, l, t, adv = raster_glyph(font, char)
            assert img.width <= CELL and img.height <= CELL
            x, y = (col * CELL, row * CELL)
            candidate.paste(img, (x, y))
            mapping[weight, char] = ((x, y, x + img.width, y + img.height), l, t, adv)
    atlas_path = OUT / 'sideZ_霞鹜文楷样本SDF.png'
    candidate.save(atlas_path)
    candidate = Image.open(atlas_path).convert('L')
    label = _ptp_config.value('input_b4a21819f2')
    header_font = ImageFont.truetype(label, 25)
    description_font = ImageFont.truetype(label, 13)
    row_font = ImageFont.truetype(label, 15)
    note_font = ImageFont.truetype(label, 12)
    side = 315
    start_y = 104
    panel_cell = 80
    line_height = 87
    width, height = (side + 10 * panel_cell + 20, start_y + len(profiles) * 2 * line_height + 38)
    canvas = Image.new('RGB', (width, height), '#eef0f4')
    draw = ImageDraw.Draw(canvas)
    draw.text((20, 12), 'Blackish House ←sideZ -Retour-  |  十字字体对照', font=header_font, fill='#172336')
    draw.text((21, 52), '上行为原字体，下行为霞鹜文楷。字形按组件原字号绘制；不是游戏截图。', font=description_font, fill='#344b60')
    draw.text((21, 75), '静态字形从原 SDF 图集读取；IBM 动态缺缓存字形从游戏内嵌字体绘制。', font=description_font, fill='#344b60')
    records = []
    for idx, (title, fid, mid, component, weight, chars) in enumerate(profiles):
        f = faces[fid]
        m = obs[mid].read_typetree()
        props = m['m_SavedProperties']
        fl = dict(props['m_Floats'])
        colors = dict(props['m_Colors'])
        assert dict(props['m_TexEnvs'])['_MainTex']['m_Texture'] == {'m_FileID': 0, 'm_PathID': f['texture_id']}
        consumer = read_component(scene_objects[component[0]][component[1]], fid, mid) if component else None
        size = consumer['text_size'] if consumer else POINT
        grad = fl['_GradientScale']
        ratio = fl['_ScaleRatioA']
        assert grad == 4
        face_color = vector_color(colors['_FaceColor'])
        outline_color = vector_color(colors['_OutlineColor'])
        material = dict(gradient=grad, dilate=fl['_FaceDilate'] * ratio * grad * 0.5, stroke=fl['_OutlineWidth'] * ratio * grad, face=face_color, outline=outline_color)
        stroke = max(material['stroke'], 0.58)
        bold = {'Medium': 0.27, 'Regular': 0.28, 'Light': 0.14}[weight] + (stroke - material['stroke']) * 0.5
        y = start_y + idx * 2 * line_height
        draw.rounded_rectangle((10, y, width - 10, y + 2 * line_height - 5), radius=7, fill='#ffffff')
        draw.text((20, y + 10), f'{title}  ·  {size:g}' + ('（字库采样）' if not consumer else ''), font=row_font, fill='#172336')
        draw.text((20, y + 38), f"原：{f['family']} {f['style']}", font=note_font, fill='#38495a')
        draw.text((20, y + line_height + 14), f'新：霞鹜文楷 {weight}', font=row_font, fill='#125a5c')
        draw.text((20, y + line_height + 41), f'保留原字号与基线  ·  细加粗 / 描边', font=note_font, fill='#536575')
        variants = []
        for col, c in enumerate(chars):
            x = side + col * panel_cell
            if c in f['chars']:
                original = atlas_glyph(alphas[fid], f['chars'][c], f['padding'])
                origin = 'game SDF atlas'
            elif fid in (66, 67):
                original = raster_glyph(dynamic, c)
                origin = 'game embedded dynamic font, CPU rasterization'
            else:
                raise ValueError(f"Original atlas missing {c} in {f['name']}")
            rect, l, t, adv = mapping[weight, c]
            target = (candidate.crop(rect), l, t, adv)
            for k, (sample, b, s) in enumerate(((original, 0, 0), (target, bold, stroke))):
                row_y = y + 4 + k * line_height
                draw.rectangle((x, row_y, x + panel_cell - 2, row_y + line_height - 10), fill='#5f7081' if mid == 7 else '#354352')
                baseline = row_y + round((line_height - 10 - size * (f['face']['ascent'] - f['face']['descent']) / POINT) * 0.5 + size * f['face']['ascent'] / POINT)
                img, dx, dy = shade(sample, size, material, b, s)
                dst = (x + panel_cell // 2 + dx, baseline + dy)
                assert dst[0] >= x and dst[1] >= row_y and (dst[0] + img.width <= x + panel_cell) and (dst[1] + img.height <= row_y + line_height - 8), (title, c, dst, img.size)
                canvas.paste(img, dst, img)
                assert img.getchannel('A').getextrema()[1] > 80, (title, c, k)
            variants.append(dict(character=c, source=origin, original_glyph_sha256=hash_bytes(original[0].tobytes()), preview_glyph_sha256=hash_bytes(target[0].tobytes()), preview_rect=rect))
        records.append(dict(use=title, asset_id=fid, atlas_id=f['texture_id'], face=f['name'], material=m['m_Name'], material_id=mid, component_file=component[0] if component else None, component=consumer, point_size=size, target_weight=weight, material_values=material, preview_bold_at_30=bold, preview_stroke_at_30=stroke, glyphs=variants))
    draw.text((21, height - 26), 'Switch v1.0.2  ·  本地字形预览  ·  渲染效果仍需以游戏实际画面为准', font=note_font, fill='#48596b')
    path = OUT / 'Blackish_House_sideZ_十字字体对照.png'
    canvas.save(path, optimize=True)
    summary = dict(status='preview_only', game_version='1.0.2', runtime_tested=False, patch_built=False, comparison_sha256=hash_bytes(path.read_bytes()), atlas_sha256=hash_bytes(atlas_path.read_bytes()), profiles=records)
    (OUT / 'font_preview_evidence.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(path, canvas.size, len(records), 'profiles;', sum((len(r['glyphs']) for r in records)), 'pairs inspected')
if __name__ == '__main__':
    main()
