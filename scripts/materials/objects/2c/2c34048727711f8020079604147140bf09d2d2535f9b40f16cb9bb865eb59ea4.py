"""Create a revised approval sample; never writes to the installed game patch."""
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
import io
import UnityPy
import shutil
SAMPLE = '永国心月花雨空魔法学'
assert len(SAMPLE) == 10
PREVIEW = WORK / 'font_preview_v3'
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
WEIGHTS = {'L': (300, -0.75), 'M': (500, -0.5), 'B': (700, 0.5), 'EB': (800, 1.0)}
SCALE_X = 1.04
SCALE_Y = 1.06

def make_face(strength_units, weight, label):
    font = TTFont(SOURCE_FONT)
    options = subset.Options()
    options.hinting = False
    options.layout_features = []
    options.name_IDs = ['*']
    options.name_legacy = True
    sub = subset.Subsetter(options=options)
    sub.populate(text=SAMPLE + ' ')
    sub.subset(font)
    for name in font.getGlyphOrder():
        glyph_id = source_font.getGlyphID(name)
        source_face.load_glyph(glyph_id, freetype.FT_LOAD_NO_SCALE | freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_NO_BITMAP)
        outline = source_face.glyph.outline
        if not outline.n_points:
            continue
        error = freetype.FT_Outline_EmboldenXY(byref(outline._FT_Outline), strength_units, strength_units)
        assert error == 0, (name, error)
        advance, _ = font['hmtx'][name]
        cell_center = advance / 2
        pen = TTGlyphPen(None)

        def point(v):
            return (round(cell_center + (v.x - cell_center) * SCALE_X), round(v.y * SCALE_Y))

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
PREVIEW.mkdir(parents=True, exist_ok=True)
originals = {weight: (WORK / 'font_preview' / f'FOT-NewRodinPro-{weight}.otf').read_bytes() for weight in WEIGHTS}
plans = []
font_blobs = {}
for weight, (weight_class, strength_px) in WEIGHTS.items():
    strength = round(strength_px * units / 32)
    blob = make_face(strength, weight_class, weight)
    font_blobs[weight] = blob
    (PREVIEW / f'VinculumSansSample-{weight}.ttf').write_bytes(blob)
    plans.append(dict(original_face=f'FOT-NewRodinPro-{weight}', original_weight=weight_class, candidate='霞鹜晰黑 MN v1.003 / 减细并放大轮廓 ' + weight, strength_units=strength, strength_32px=strength * 32 / units, scale_x=SCALE_X, scale_y=SCALE_Y, original=statistics(originals[weight]), replacement=statistics(blob), glyph_advances_preserved=True, candidate_sha256=sha(PREVIEW / f'VinculumSansSample-{weight}.ttf'), weight_status='locally derived sample; not an official multi-weight release'))
env = UnityPy.load(str(ORIGINAL_BUNDLE))
before = {obj.path_id: obj.get_raw_data() for obj in env.objects}
selected_ids = {}
for obj in env.objects:
    if obj.type.name != 'Font':
        continue
    tree = obj.read_typetree()
    weight = tree['m_Name'].rsplit('-', 1)[1]
    if weight not in font_blobs:
        continue
    selected_ids[obj.path_id] = weight
    tree['m_FontData'] = list(font_blobs[weight])
    tree['m_Name'] = 'Vinculum Sans Sample ' + weight
    tree['m_FontNames'] = ['Vinculum Sans Sample']
    obj.save_typetree(tree)
sample_bundle = next(iter(env.files.values())).save(packer='original')
sample_path = PREVIEW / '仅供预览的字库样本.jp'
sample_path.write_bytes(sample_bundle)
readback = {}
for obj in UnityPy.load(str(sample_path)).objects:
    if obj.path_id in selected_ids:
        tree = obj.read_typetree()
        weight = selected_ids[obj.path_id]
        readback[weight] = bytes(tree['m_FontData'])
        assert readback[weight] == font_blobs[weight]
    else:
        assert obj.get_raw_data() == before[obj.path_id]
assert len(readback) == 4
LABEL_CACHE = {}

def label(draw, pos, text, size=24, color=(41, 48, 65)):
    if size not in LABEL_CACHE:
        LABEL_CACHE[size] = ImageFont.truetype(str(LABEL_FONT), size)
    draw.text(pos, text, font=LABEL_CACHE[size], fill=color)
canvas = Image.new('RGB', (1500, 1270), (237, 241, 246))
draw = ImageDraw.Draw(canvas)
label(draw, (40, 22), 'Vinculum Hearts｜NewRodin → 霞鹜晰黑 · B/EB轻量调整 V3', 34)
label(draw, (42, 73), '同一组十字、同为32像素；候选字形轮廓横向×1.04、纵向×1.06，字距不变', 23)
label(draw, (48, 119), '原游戏内嵌 NewRodin', 26)
label(draw, (795, 119), '拟用霞鹜晰黑 MN · 减细并放大', 26)
descriptions = {'L': 'L / 细体', 'M': 'M / 中等 · 正文与现有界面实际引用', 'B': 'B / 粗体', 'EB': 'EB / 特粗'}
for index, weight in enumerate(WEIGHTS):
    y = 165 + index * 246
    draw.rounded_rectangle((26, y, 1474, y + 231), radius=16, fill=(255, 255, 255))
    label(draw, (45, y + 12), descriptions[weight], 24)
    params = next((p for p in plans if p['original_face'].endswith('-' + weight)))
    label(draw, (795, y + 12), f"{weight}｜减细 {params['strength_32px']:+.3f}px · 字面 ×{SCALE_X:.2f}/×{SCALE_Y:.2f}", 21)
    for x, data in ((47, originals[weight]), (795, readback[weight])):
        native = strip(data)
        canvas.paste(native, (x, y + 49))
        label(draw, (x + 365, y + 61), '原尺寸 32 px', 19, (100, 110, 128))
        zoom = native.resize((native.width * 2, native.height * 2), Image.Resampling.NEAREST)
        canvas.paste(zoom, (x, y + 106))
        label(draw, (x, y + 207), '上：原尺寸\u3000下：同一字形像素放大 2×', 18, (100, 110, 128))
label(draw, (42, 1167), '候选轮廓在实际Unity字库对象中序列化并回读；字距、字号和行距参数不变。', 22)
label(draw, (42, 1207), '这是字体字形的CPU渲染预览，非游戏截图。十个示例字均来自游戏中日文原字体对象。', 20)
matrix_path = PUBLIC / 'NewRodin与霞鹜晰黑_十字四字重对比_v3.png'
canvas.save(matrix_path)
sizes = [('快进提示', 14), ('关闭按钮', 20), ('系统提示', 23), ('姓名输入', 24), ('名札', 26), ('选项', 30), ('正文', 32), ('存档摘要', 34), ('相册标题', 36), ('菜单标题', 42)]
canvas = Image.new('RGB', (1340, 1130), (237, 241, 246))
draw = ImageDraw.Draw(canvas)
label(draw, (34, 20), '实际使用的 M 字重 · 保留已确认的 V2 尺寸', 30)
label(draw, (34, 74), '左：原版 NewRodin M\u3000\u3000右：候选 M\u3000\u3000实际字号和字距均沿用原版', 22)
for index, (surface, size) in enumerate(sizes):
    y = 126 + index * 92
    draw.rounded_rectangle((24, y, 1316, y + 81), radius=10, fill=(255, 255, 255))
    label(draw, (36, y + 15), f'{surface}\n{size}px', 20)
    for x, data in ((240, originals['M']), (790, readback['M'])):
        glyphs = strip(data, size, shadow=surface == '快进提示')
        canvas.paste(glyphs, (x, y + (81 - glyphs.height) // 2))
label(draw, (34, 1070), '14px快进提示保留原版1px半透明阴影；其余保留原版无描边效果。', 21)
size_path = PUBLIC / 'M字重_原版常用字号对比_v3.png'
canvas.save(size_path)
report = dict(status='awaiting_user_preview_approval', revision=3, change_requested='保持V2字形尺寸，进一步减轻霞鹜晰黑B和EB字重', sample=SAMPLE, sample_count=10, method='FreeType outline embolden/erode and geometric scale; isolated Unity Font object write/readback; Pillow FreeType raster', source_font_path=str(SOURCE_FONT), source_font_sha256=sha(SOURCE_FONT), original_source_bundle_sha256=sha(ORIGINAL_BUNDLE), sample_bundle_sha256=sha(sample_path), sample_bundle_path=str(sample_path), sample_size_px=32, source_units_per_em=units, scale_x=SCALE_X, scale_y=SCALE_Y, replacement_faces=plans, font_component_style=0, geometry_and_serialized_font_metrics='unchanged in isolated sample except glyph outlines and matching left bearings', glyph_advances_preserved=True, original_effects=json.loads((WORK / 'font_preview' / 'source_effects.json').read_text(encoding='utf-8')), images=[str(matrix_path), str(size_path)], runtime_tested=False, note='Approval sample only. No full patch built, old patch unchanged. Use these contours only after explicit approval.')
save(PUBLIC / '预览参数与核验_v3.json', report)
save(PREVIEW / 'candidate_pending_v3.json', report)
for file in ('LICENSE.md', 'LICENSE_CHT.md', 'README.md', '来源与校验.json'):
    source = SOURCE_FONT.parent / file
    if source.exists():
        shutil.copy2(source, PUBLIC / ('霞鹜晰黑_' + file))
log(_ptp_config.value('text_data_33f1e084af'))
print(matrix_path)
print(size_path)
