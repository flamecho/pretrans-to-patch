import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFilter, ImageFont
FONT_BUNDLE = Path(_ptp_config.value('input_964fbf30a6'))
OUTPUT = Path(_ptp_config.value('input_9f3e56cb70'))
LABEL_FONT = Path(_ptp_config.value('input_f155a1a878'))
FONT_NAME = 'FOT-TsukuBMinPr6-D SDF'
SAMPLE = '的一不国和生日人心夜'

def main() -> None:
    env = UnityPy.load(str(FONT_BUNDLE))
    objects = {obj.path_id: obj for obj in env.objects}
    asset = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '') == FONT_NAME))
    data = asset.read_typetree()
    atlas = objects[data['m_AtlasTextures'][0]['m_PathID']].read().image
    characters = {entry['m_Unicode']: entry for entry in data['m_CharacterTable']}
    glyphs = {entry['m_Index']: entry for entry in data['m_GlyphTable']}
    material = objects[data['m_Material']['m_PathID']].read_typetree()
    material_floats = dict(material['m_SavedProperties']['m_Floats'])
    title_font = ImageFont.truetype(str(LABEL_FONT), 30)
    subtitle_font = ImageFont.truetype(str(LABEL_FONT), 18)
    code_font = ImageFont.truetype(str(LABEL_FONT), 15)
    width, height = (1560, 330)
    margin, cell_width = (60, 144)
    card_top, card_height = (112, 166)
    image = Image.new('RGB', (width, height), (248, 247, 244))
    draw = ImageDraw.Draw(image)
    draw.text((margin, 20), '原版游戏字体 · 十字样', font=title_font, fill=(31, 41, 55))
    draw.text((margin, 64), f'{FONT_NAME}\u3000|\u3000原版 font_jp 字体资产\u3000|\u3000字库点数：60 pt', font=subtitle_font, fill=(71, 85, 105))
    for index, char in enumerate(SAMPLE):
        x = margin + index * cell_width
        draw.rounded_rectangle((x, card_top, x + cell_width - 8, card_top + card_height), radius=12, fill=(255, 255, 255), outline=(224, 226, 229), width=1)
        character = characters[ord(char)]
        glyph = glyphs[character['m_GlyphIndex']]
        rect = glyph['m_GlyphRect']
        gx, gy, gw, gh = (rect['m_X'], rect['m_Y'], rect['m_Width'], rect['m_Height'])
        sdf = atlas.crop((gx, atlas.height - (gy + gh), gx + gw, atlas.height - gy)).getchannel('A')
        target_w = round(gw * 1.58)
        target_h = round(gh * 1.58)
        sdf = sdf.resize((target_w, target_h), Image.Resampling.LANCZOS)
        coverage = sdf.point(lambda value: max(0, min(255, round((value - 120) * 255 / 20))))
        canvas = Image.new('L', (108, 108), 0)
        canvas.paste(coverage, ((108 - target_w) // 2, (108 - target_h) // 2))
        glyph_layer = Image.new('RGBA', (108, 108), (31, 38, 51, 0))
        if 'UNDERLAY_ON' in material.get('m_ValidKeywords', []):
            dilation = max(1, round(material_floats.get('_UnderlayDilate', 0)))
            spread = canvas.filter(ImageFilter.MaxFilter(dilation * 2 + 1))
            underlay = Image.new('RGBA', (108, 108), (75, 82, 94, 0))
            underlay.putalpha(spread.point(lambda value: round(value * 0.34)))
            dx = round(material_floats.get('_UnderlayOffsetX', 0) * 1.58)
            dy = round(abs(material_floats.get('_UnderlayOffsetY', 0)) * 1.58)
            shifted = Image.new('RGBA', (108, 108), (0, 0, 0, 0))
            shifted.alpha_composite(underlay, (dx, dy))
            glyph_layer.alpha_composite(shifted)
        foreground = Image.new('RGBA', (108, 108), (25, 34, 49, 0))
        foreground.putalpha(canvas)
        glyph_layer.alpha_composite(foreground)
        image.paste(glyph_layer, (x + (cell_width - 8 - 108) // 2, card_top + 8), glyph_layer)
        draw.text((x + (cell_width - 8) // 2, card_top + 128), f'U+{ord(char):04X}', font=code_font, fill=(100, 116, 139), anchor='mm')
    draw.text((margin, 292), '字形直接取自原版 8192×4096 SDF 图集；按原材质的下层效果近似渲染。此图不是游戏截图。', font=code_font, fill=(100, 116, 139))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUTPUT)
    print(f'{OUTPUT}\t{image.size}\t{FONT_NAME}\t{len(SAMPLE)} glyphs')
if __name__ == '__main__':
    main()
