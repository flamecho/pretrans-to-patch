raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFont, ImageFilter
base = Path(_ptp_config.value('input_5298212e10'))
font_bundle = base / 'StreamingAssets' / 'font' / 'font_jp'
env = UnityPy.load(str(font_bundle))
by_id = {o.path_id: o for o in env.objects}
font_assets = {}
for obj in env.objects:
    if obj.type.name == 'MonoBehaviour':
        n = obj.peek_name() or ''
        if n.startswith('FOT-Tsuku') and n.endswith(' SDF'):
            font_assets[n] = obj.read_typetree()
sample = '的一不国和生日人心夜'
assert len(sample) == 10
atlas_pid = font_assets['FOT-TsukuBMinPr6-D SDF']['m_AtlasTextures'][0]['m_PathID']
atlas = by_id[atlas_pid].read().image

def pairs(seq):
    return {k: v for k, v in seq}

def face_mask(ch):
    data = font_assets['FOT-TsukuBMinPr6-D SDF']
    chars = {e['m_Unicode']: e for e in data['m_CharacterTable']}
    ce = chars[ord(ch)]
    gi = ce['m_GlyphIndex'] - 1
    glyph = data['m_GlyphTable'][gi]
    assert glyph['m_Index'] == ce['m_GlyphIndex']
    r = glyph['m_GlyphRect']
    x, y, w, h = (r['m_X'], r['m_Y'], r['m_Width'], r['m_Height'])
    crop = atlas.crop((x, atlas.height - (y + h), x + w, atlas.height - y)).getchannel('A')
    coverage = crop.point(lambda v: max(0, min(255, round((v - 120) * 255 / 20))))
    target = (round(w * 42 / 60), round(h * 42 / 60))
    coverage = coverage.resize(target, Image.Resampling.LANCZOS)
    cell = Image.new('L', (60, 60), 0)
    cell.paste(coverage, ((60 - target[0]) // 2, (60 - target[1]) // 2))
    return cell
fonts_dir = Path(_ptp_config.value('input_a92adc121c'))
regular = ImageFont.truetype(str(fonts_dir / 'SourceHanSerifSC-Regular.otf'), 42 * 4)
semibold = ImageFont.truetype(str(fonts_dir / 'SourceHanSerifSC-SemiBold.otf'), 42 * 4)
label_font = ImageFont.truetype(str(Path(_ptp_config.value('input_8cfdf9e271')) / 'SourceHanSansSC-Regular.otf'), 20)
small_font = ImageFont.truetype(str(Path(_ptp_config.value('input_8cfdf9e271')) / 'SourceHanSansSC-Regular.otf'), 15)
body_font = ImageFont.truetype(str(Path(_ptp_config.value('input_8cfdf9e271')) / 'SourceHanSansSC-Regular.otf'), 17)
mappings = [('FOT-TsukuAntiqueSMinStd-L', '原标记 L（轻）', regular, 'Light：思源宋体 SC Regular，约 -0.4 px 轻化', 'light', 'FOT-TsukuAntiqueSMinStd-L SDF'), ('FOT-TsukuCVintageMinSPro-R', '原标记 R（常规）', regular, 'Regular：思源宋体 SC Regular', 'regular', 'FOT-TsukuCVintageMinSPro-R SDF'), ('FOT-TsukuAOldMinPr6N-M', '原标记 M（中等）', regular, 'Medium：思源宋体 SC Regular，约 +0.35 px 加粗', 'medium', 'FOT-TsukuAOldMinPr6N-M SDF'), ('FOT-TsukuBMinPr6-D', '原标记 D（Demi）', semibold, 'SemiBold：思源宋体 SC SemiBold 600', 'semibold', 'FOT-TsukuBMinPr6-D SDF')]

def candidate_mask(ch, font, style):
    canvas = Image.new('L', (60 * 4, 60 * 4), 0)
    d = ImageDraw.Draw(canvas)
    d.text((30 * 4, 30 * 4), ch, font=font, fill=255, anchor='mm')
    if style == 'light':
        canvas = canvas.filter(ImageFilter.MinFilter(3))
    elif style == 'medium':
        canvas = canvas.filter(ImageFilter.MaxFilter(3))
    return canvas.resize((60, 60), Image.Resampling.LANCZOS)

def paint(mask, material=None):
    cell = Image.new('RGBA', (60, 60), (255, 255, 255, 0))
    if material:
        mat = by_id[font_assets[material]['m_Material']['m_PathID']].read_typetree()
        keywords = mat.get('m_ValidKeywords', [])
        fl = pairs(mat.get('m_SavedProperties', {}).get('m_Floats', []))
        if 'UNDERLAY_ON' in keywords:
            shadow = mask.filter(ImageFilter.MaxFilter(3))
            soft = float(fl.get('_UnderlaySoftness', 0) or 0)
            if soft > 0:
                shadow = shadow.filter(ImageFilter.GaussianBlur(min(soft * 1.3, 1.2)))
            ox = round(float(fl.get('_UnderlayOffsetX', 0) or 0) * 0.7)
            oy = round(abs(float(fl.get('_UnderlayOffsetY', 0) or 0)) * 0.7)
            sh = Image.new('L', (60, 60), 0)
            sh.paste(shadow, (max(-5, min(5, ox)), max(-5, min(5, oy))))
            sh.putalpha(sh) if sh.mode == 'RGBA' else None
            shadow_layer = Image.new('RGBA', (60, 60), (70, 70, 70, 0))
            shadow_layer.putalpha(shadow.point(lambda v: int(v * 0.28)))
            cell.alpha_composite(shadow_layer)
    fill = Image.new('RGBA', (60, 60), (24, 31, 45, 0))
    fill.putalpha(mask)
    cell.alpha_composite(fill)
    return cell
W = 1740
margin = 36
header_h = 212
row_h = 156
footer_h = 82
H = header_h + row_h * len(mappings) + footer_h
im = Image.new('RGB', (W, H), (247, 246, 242))
d = ImageDraw.Draw(im)
d.text((margin, 24), '字体替换候选对比 · 十个汉字', font=ImageFont.truetype(str(Path(_ptp_config.value('input_8cfdf9e271')) / 'SourceHanSansSC-Regular.otf'), 30), fill=(31, 41, 55))
d.text((margin, 68), '字样：' + '  '.join(sample) + '    |    样例字号：TMP 42 pt（当前场景 MainText 占位组件），字库原始点数：60 pt', font=body_font, fill=(55, 65, 81))
d.text((margin, 100), '左侧：从补丁 font_jp 内实际 TMP SDF 字图、字符表和图集裁取；右侧：拟用思源宋体 SC 对应字重。相同横向位置即同一 Unicode 字。', font=body_font, fill=(55, 65, 81))
d.text((margin, 132), '说明：当前补丁把四个 Tsuku 对象合并到同一套 “LMM Chinese SDF” 图集；左边是补丁当前实际字形，不是未修改的原版 FOT 字面。', font=small_font, fill=(153, 65, 35))
d.text((margin, 156), '提供的 XCI 根 HFS0 校验未通过，暂时无法安全取得真正原版 font_jp。请先审阅右侧替代字体；左侧仅作当前补丁字库参照。', font=small_font, fill=(153, 65, 35))
left_x = 420
pair_w = 126
d.text((left_x, 183), 'A 当前补丁 SDF        B 拟用 Source Han Serif SC', font=small_font, fill=(71, 85, 105))
for ri, (orig, wt, font, proposal, style, asset_name) in enumerate(mappings):
    y = header_h + ri * row_h
    d.rounded_rectangle((margin, y + 6, W - margin, y + row_h - 8), radius=14, fill=(255, 255, 255), outline=(220, 223, 228), width=1)
    d.text((margin + 16, y + 18), orig, font=ImageFont.truetype(str(Path(_ptp_config.value('input_8cfdf9e271')) / 'SourceHanSansSC-Regular.otf'), 17), fill=(31, 41, 55))
    d.text((margin + 16, y + 48), wt, font=small_font, fill=(100, 116, 139))
    proposal_lines = {'light': ['Light：思源宋体 SC Regular', '约 -0.4 px 轻化'], 'regular': ['Regular：思源宋体 SC Regular'], 'medium': ['Medium：思源宋体 SC Regular', '约 +0.35 px 加粗'], 'semibold': ['SemiBold：思源宋体 SC SemiBold 600']}[style]
    for pi, line in enumerate(proposal_lines):
        d.text((margin + 16, y + 77 + pi * 19), line, font=small_font, fill=(55, 65, 81))
    current_mat = asset_name
    for ci, ch in enumerate(sample):
        x = left_x + ci * pair_w
        src = paint(face_mask(ch), current_mat)
        dst = paint(candidate_mask(ch, font, style))
        im.paste(src, (x, y + 20), src)
        im.paste(dst, (x + 60, y + 20), dst)
        d.text((x + 63, y + 118), ch, font=label_font, fill=(71, 85, 105), anchor='mm')
        if ci < 9:
            d.line((x + pair_w - 4, y + 18, x + pair_w - 4, y + 101), fill=(234, 236, 239), width=1)
footer_y = header_h + row_h * len(mappings) + 8
d.text((margin, footer_y), 'A：当前补丁实际图集（四个对象共用 8192×8192 atlas）；B：思源宋体 SC。CPU 预览按 SDF alpha 与现有 TMP 材质效果近似，不是游戏截图。', font=small_font, fill=(71, 85, 105))
d.text((margin, footer_y + 25), 'Light / Medium 为 Regular 字面上的轻量形态调整；确认后才会制作整套 SDF 并写入补丁。请先确认这组字重映射与视觉方向。', font=small_font, fill=(71, 85, 105))
out = Path(_ptp_config.value('input_be28456bee'))
out.parent.mkdir(parents=True, exist_ok=True)
im.save(out)
print(out, im.size)
