raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFont, ImageFilter
base = Path(_ptp_config.value('input_f39d1a8669'))
env = UnityPy.load(str(base / 'StreamingAssets' / 'font' / 'font_jp'))
byid = {o.path_id: o for o in env.objects}
obj = next((o for o in env.objects if o.type.name == 'MonoBehaviour' and (o.peek_name() or '') == 'FOT-TsukuBMinPr6-D SDF'))
t = obj.read_typetree()
atlas = byid[t['m_AtlasTextures'][0]['m_PathID']].read().image
entries = {e['m_Unicode']: e for e in t['m_CharacterTable']}
chars = '的一不国和生日人心夜'
font_path = Path(_ptp_config.value('input_9d918621e3'))
label = ImageFont.truetype(str(font_path), 16)
title = ImageFont.truetype(str(font_path), 29)
body = ImageFont.truetype(str(font_path), 17)
cell_w = 122
margin = 32
top = 170
row_h = 146
W = margin * 2 + cell_w * len(chars)
H = top + row_h + 36
im = Image.new('RGB', (W, H), (248, 247, 244))
d = ImageDraw.Draw(im)
d.text((margin, 22), '当前补丁字库 · 十字样', font=title, fill=(31, 41, 55))
d.text((margin, 65), '资源名：FOT-TsukuBMinPr6-D SDF\u3000|\u300010 个字符取自该 TMP 字体资产的字符表与 SDF 图集', font=body, fill=(55, 65, 81))
d.text((margin, 95), '说明：现有补丁将此字体资源改写为 “LMM Chinese SDF”；因此这张图展示的是补丁当前实际字形，不是未修改的原版 FOT 字面。', font=body, fill=(153, 65, 35))
mat = byid[t['m_Material']['m_PathID']].read_typetree()
kw = mat.get('m_ValidKeywords', [])
for i, ch in enumerate(chars):
    x = margin + i * cell_w
    d.rounded_rectangle((x, top, x + cell_w - 7, top + row_h - 10), radius=11, fill=(255, 255, 255), outline=(223, 225, 229), width=1)
    e = entries[ord(ch)]
    gi = e['m_GlyphIndex'] - 1
    g = t['m_GlyphTable'][gi]
    r = g['m_GlyphRect']
    x0, y0, w, h = (r[k] for k in ('m_X', 'm_Y', 'm_Width', 'm_Height'))
    crop = atlas.crop((x0, atlas.height - (y0 + h), x0 + w, atlas.height - y0)).getchannel('A')
    mask = crop.point(lambda v: max(0, min(255, round((v - 120) * 255 / 20))))
    size = (round(w * 42 / 60), round(h * 42 / 60))
    mask = mask.resize(size, Image.Resampling.LANCZOS)
    cell = Image.new('L', (60, 60), 0)
    cell.paste(mask, ((60 - size[0]) // 2, (60 - size[1]) // 2))
    glyph = Image.new('RGBA', (60, 60), (25, 34, 49, 0))
    glyph.putalpha(cell)
    if 'UNDERLAY_ON' in kw:
        shadow = cell.filter(ImageFilter.MaxFilter(3))
        layer = Image.new('RGBA', (60, 60), (60, 65, 72, 0))
        layer.putalpha(shadow.point(lambda v: int(v * 0.24)))
        glyph.alpha_composite(layer, (1, 1))
        fg = Image.new('RGBA', (60, 60), (25, 34, 49, 0))
        fg.putalpha(cell)
        glyph.alpha_composite(fg)
    im.paste(glyph, (x + (cell_w - 7 - 60) // 2, top + 9), glyph)
    d.text((x + (cell_w - 7) // 2, top + 101), ch, font=ImageFont.truetype(str(font_path), 24), fill=(71, 85, 105), anchor='mm')
    d.text((x + (cell_w - 7) // 2, top + 126), f'U+{ord(ch):04X}', font=label, fill=(113, 124, 140), anchor='mm')
out = Path(_ptp_config.value('input_3a69c3229b'))
out.parent.mkdir(parents=True, exist_ok=True)
im.save(out)
print(out, im.size)
