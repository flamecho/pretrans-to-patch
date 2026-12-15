"""Create only an approval sample, not a deployable game patch.

Every candidate glyph is written to a TTF, embedded in an isolated copy of the
game Font objects, reopened, and rendered from those reopened bytes.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
sys.path.insert(0, str(WORK / 'font_dependencies'))
import freetype
from ctypes import byref
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools import subset
from PIL import Image, ImageDraw, ImageFont
import numpy as np
import copy
import io
import UnityPy
import shutil
SAMPLE = '永国心月花雨空魔法学'
assert len(SAMPLE) == 10
PREVIEW = WORK / 'font_preview'
PUBLIC = DURABLE / '字体预览'
PUBLIC.mkdir(exist_ok=True)
SOURCE_FONT = ROOT / 'resources/fonts/lxgw-xihei/LxgwXiHeiMN-v1.003.ttf'
ORIGINAL_BUNDLE = WORK / 'unpacked/romfs/Data/StreamingAssets/prefab/advui.jp'
LABEL_FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'
source_font = TTFont(SOURCE_FONT)
source_face = freetype.Face(str(SOURCE_FONT))
units = source_font['head'].unitsPerEm
source_cmap = source_font.getBestCmap()
assert all((ord(c) in source_cmap for c in SAMPLE))

def make_face(strength_units, weight, label):
    """Use one global symmetric contour offset; retain every natural advance."""
    font = TTFont(SOURCE_FONT)
    options = subset.Options()
    options.hinting = False
    options.layout_features = []
    options.name_IDs = ['*']
    options.name_legacy = True
    sub = subset.Subsetter(options=options)
    sub.populate(text=SAMPLE + ' ')
    sub.subset(font)
    if strength_units:
        for name in font.getGlyphOrder():
            source_face.load_glyph(source_font.getGlyphID(name), freetype.FT_LOAD_NO_SCALE | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_BITMAP)
            outline = source_face.glyph.outline
            if not outline.n_points:
                continue
            error = freetype.FT_Outline_EmboldenXY(byref(outline._FT_Outline), strength_units, strength_units)
            assert error == 0, (name, error)
            pen = TTGlyphPen(None)
            shift = strength_units / 2

            def point(v):
                return (round(v.x - shift), round(v.y - shift))

            def move(v, context):
                if context[0]:
                    pen.closePath()
                pen.moveTo(point(v))
                context[0] = True

            def line(v, context):
                pen.lineTo(point(v))

            def conic(control, v, context):
                pen.qCurveTo(point(control), point(v))

            def cubic(a, b, v, context):
                raise AssertionError('Expected quadratic TrueType contours')
            state = [False]
            outline.decompose(state, move, line, conic, cubic)
            if state[0]:
                pen.closePath()
            font['glyf'][name] = pen.glyph()
            glyph = font['glyf'][name]
            glyph.recalcBounds(font['glyf'])
            advance, _ = font['hmtx'][name]
            font['hmtx'][name] = (advance, glyph.xMin)
    font['OS/2'].usWeightClass = weight
    font['OS/2'].fsSelection &= ~(1 << 0 | 1 << 5 | 1 << 6)
    font['OS/2'].fsSelection |= 1 << 5 if weight >= 700 else 1 << 6
    font['head'].macStyle = 1 if weight >= 700 else 0
    family = 'Vinculum Sans Sample'
    names = {1: family, 2: label, 3: family + ' ' + label + ' 20261203', 4: family + ' ' + label, 6: 'VinculumSansSample-' + label, 16: family, 17: label}
    for record in font['name'].names:
        if record.nameID in names:
            record.string = names[record.nameID].encode(record.getEncoding())
    buffer = io.BytesIO()
    font.save(buffer)
    return buffer.getvalue()

def strip(blob, size=32, color=(50, 50, 50), shadow=False):
    font = ImageFont.truetype(io.BytesIO(blob), size)
    width = round(font.getlength(SAMPLE)) + 12
    image = Image.new('RGB', (width, max(48, size + 16)), (250, 249, 245))
    draw = ImageDraw.Draw(image)
    baseline = size + 3
    if shadow:
        draw.text((7, baseline + 1), SAMPLE, font=font, anchor='ls', fill=(125, 125, 125))
    draw.text((6, baseline), SAMPLE, font=font, anchor='ls', fill=color)
    return image

def statistics(blob, size=32):
    font = ImageFont.truetype(io.BytesIO(blob), size)
    image = Image.new('L', (600, 100))
    ImageDraw.Draw(image).text((10, 55), SAMPLE, font=font, anchor='ls', fill=255)
    array = np.asarray(image)
    return dict(alpha_area=float(array.sum()) / 255, bbox=font.getbbox(SAMPLE, anchor='ls'), advance=font.getlength(SAMPLE), metrics=font.getmetrics())
print('Source font', units, source_font['OS/2'].usWeightClass, source_font['hhea'].ascent, source_font['hhea'].descent, flush=True)
originals = {}
for weight in ('L', 'M', 'B', 'EB'):
    path = PREVIEW / f'FOT-NewRodinPro-{weight}.otf'
    originals[weight] = path.read_bytes()
candidate_pixels = [-0.5, -0.375, -0.25, -0.125, 0, 0.125, 0.25, 0.375, 0.5, 0.625, 0.75, 0.875, 1, 1.125, 1.25, 1.5, 1.75, 2, 2.25, 2.5, 2.75, 3, 3.25, 3.5, 4]
candidate_strengths = [round(px * units / 32) for px in candidate_pixels]
candidate_data = {}
calibration = []
for strength in candidate_strengths:
    blob = make_face(strength, 400, 'Calibration')
    candidate_data[strength] = blob
    calibration.append(dict(strength_units=strength, **statistics(blob)))
    print('Candidate', strength, calibration[-1]['alpha_area'], flush=True)
save(PREVIEW / 'weight_calibration_candidates.json', calibration)
plans = []
font_blobs = {}
for weight, weight_class in (('L', 300), ('M', 500), ('B', 700), ('EB', 800)):
    original_stats = statistics(originals[weight])
    selected = min(calibration, key=lambda v: abs(v['alpha_area'] - original_stats['alpha_area']))
    strength = selected['strength_units']
    selection_basis = 'closest ink area to original at32px'
    if weight == 'EB':
        strength = round(2.5 * units / 32)
        selection_basis = 'visual counter-space preservation at32px'
    blob = make_face(strength, weight_class, weight)
    font_blobs[weight] = blob
    path = PREVIEW / f'VinculumSansSample-{weight}.ttf'
    path.write_bytes(blob)
    plans.append(dict(original_face=f'FOT-NewRodinPro-{weight}', original_weight=weight_class, candidate='霞鹜晰黑 MN v1.003 / 校准派生 ' + weight, strength_units=strength, strength_32px=strength * 32 / units, selection_basis=selection_basis, original=original_stats, replacement=statistics(blob), candidate_sha256=sha(path), weight_status='locally derived sample; not an official multi-weight release'))
    print('SELECTED', weight, strength, original_stats['alpha_area'], statistics(blob)['alpha_area'], flush=True)
env = UnityPy.load(str(ORIGINAL_BUNDLE))
before = {o.path_id: o.get_raw_data() for o in env.objects}
selected_ids = {}
for obj in env.objects:
    if obj.type.name != 'Font':
        continue
    tree = obj.read_typetree()
    weight = tree['m_Name'].rsplit('-', 1)[1]
    selected_ids[obj.path_id] = weight
    tree['m_FontData'] = list(font_blobs[weight])
    tree['m_Name'] = 'Vinculum Sans Sample ' + weight
    tree['m_FontNames'] = ['Vinculum Sans Sample']
    obj.save_typetree(tree)
bundle = next(iter(env.files.values())).save(packer='original')
sample_path = PREVIEW / '仅供预览的字库样本.jp'
sample_path.write_bytes(bundle)
readback = {}
for obj in UnityPy.load(str(sample_path)).objects:
    if obj.path_id in selected_ids:
        tree = obj.read_typetree()
        weight = selected_ids[obj.path_id]
        data = bytes(tree['m_FontData'])
        assert data == font_blobs[weight]
        readback[weight] = data
    elif obj.path_id not in selected_ids:
        assert obj.get_raw_data() == before[obj.path_id]
assert len(readback) == 4
LABEL_CACHE = {}

def label(draw, pos, text, size=24, color=(41, 48, 65)):
    if size not in LABEL_CACHE:
        LABEL_CACHE[size] = ImageFont.truetype(str(LABEL_FONT), size)
    draw.text(pos, text, font=LABEL_CACHE[size], fill=color)
canvas = Image.new('RGB', (1500, 1270), (237, 241, 246))
draw = ImageDraw.Draw(canvas)
label(draw, (40, 22), 'Vinculum Hearts｜NewRodin → 霞鹜晰黑', 36)
label(draw, (42, 73), '相同十字：永国心月花雨空魔法学\u3000｜\u3000同为32像素，保留自然字宽与共同基线', 24)
label(draw, (48, 119), '原游戏内嵌 NewRodin', 26)
label(draw, (795, 119), '拟用霞鹜晰黑 MN · 校准字重', 26)
descriptions = {'L': 'L / 细体', 'M': 'M / 中等 · 正文与现有界面实际引用', 'B': 'B / 粗体', 'EB': 'EB / 特粗'}
for index, weight in enumerate(('L', 'M', 'B', 'EB')):
    y = 165 + index * 246
    draw.rounded_rectangle((26, y, 1474, y + 231), radius=16, fill=(255, 255, 255))
    label(draw, (45, y + 12), descriptions[weight], 24)
    plan = plans[index]
    strength = plan['strength_32px']
    label(draw, (795, y + 12), f'{weight} 校准｜轮廓总扩张 {strength:+.3f} px', 24)
    for x, data in ((47, originals[weight]), (795, readback[weight])):
        native = strip(data)
        canvas.paste(native, (x, y + 49))
        label(draw, (x + 365, y + 61), '原尺寸 32 px', 19, (100, 110, 128))
        zoom = native.resize((native.width * 2, native.height * 2), Image.Resampling.NEAREST)
        canvas.paste(zoom, (x, y + 106))
        label(draw, (x, y + 207), '上：原尺寸\u3000下：同一字形像素放大 2×', 18, (100, 110, 128))
label(draw, (42, 1167), '原版字体与候选均从游戏字库对象回读；候选粗细已写入实际字形轮廓。', 23)
label(draw, (42, 1207), '本图为字体字形的CPU渲染预览，非游戏截图。原字号、原布局及原生阴影参数保留。', 21)
matrix_path = PUBLIC / 'NewRodin与霞鹜晰黑_十字四字重对比.png'
canvas.save(matrix_path)
sizes = [('快进提示', 14), ('关闭按钮', 20), ('系统提示', 23), ('姓名输入', 24), ('名札', 26), ('选项', 30), ('正文', 32), ('存档摘要', 34), ('相册标题', 36), ('菜单标题', 42)]
canvas = Image.new('RGB', (1340, 1130), (237, 241, 246))
draw = ImageDraw.Draw(canvas)
label(draw, (34, 20), '实际使用的 M 字重｜各界面保持原版字号', 32)
label(draw, (34, 74), '左：原版 NewRodin M\u3000\u3000右：霞鹜晰黑 M 校准｜均为实际像素尺寸', 23)
for index, (surface, size) in enumerate(sizes):
    y = 126 + index * 92
    draw.rounded_rectangle((24, y, 1316, y + 81), radius=10, fill=(255, 255, 255))
    label(draw, (36, y + 15), f'{surface}\n{size}px', 20)
    for x, data in ((240, originals['M']), (790, readback['M'])):
        glyphs = strip(data, size, shadow=surface == '快进提示')
        canvas.paste(glyphs, (x, y + (81 - glyphs.height) // 2))
label(draw, (34, 1070), '14px快进提示保留原版1px半透明阴影；其余按原版无额外描边的样式展示。', 21)
size_path = PUBLIC / 'M字重_原版常用字号对比.png'
canvas.save(size_path)
report = dict(status='awaiting_user_preview_approval', sample=SAMPLE, sample_count=10, method='FontTools subset; FreeType outline offset; isolated Unity Font object write/readback; Pillow FreeType raster at native point size', source_font_path=str(SOURCE_FONT), source_font_sha256=sha(SOURCE_FONT), original_source_bundle_sha256=sha(ORIGINAL_BUNDLE), sample_bundle_sha256=sha(sample_path), sample_bundle_path=str(sample_path), sample_size_px=32, source_units_per_em=units, replacement_faces=plans, font_component_style=0, geometry_and_serialized_font_metrics='unchanged in isolated sample', glyph_advances_preserved=True, original_effects=json.loads((PREVIEW / 'source_effects.json').read_text(encoding='utf-8')), images=[str(matrix_path), str(size_path)], runtime_tested=False, note='Approval sample only. No full patch built, old patch unchanged. Match these exact sample contours again in the full font after approval.')
save(PUBLIC / '预览参数与核验.json', report)
save(PREVIEW / 'approved_candidate_pending.json', report)
for file in ('LICENSE.md', 'LICENSE_CHT.md', 'README.md', '来源与校验.json'):
    source = SOURCE_FONT.parent / file
    if source.exists():
        shutil.copy2(source, PUBLIC / ('霞鹜晰黑_' + file))
log(_ptp_config.value('text_data_8fbee259c4'))
print(matrix_path)
print(size_path)
