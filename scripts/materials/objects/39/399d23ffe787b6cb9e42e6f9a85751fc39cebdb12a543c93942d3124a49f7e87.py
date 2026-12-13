import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFilter, ImageFont
FONT_BUNDLE = Path(_ptp_config.value('input_9fb73f29b4'))
FONT_DIR = Path(_ptp_config.value('input_07aa9475a9'))
LABEL_FONT = Path(_ptp_config.value('input_7aad200367'))
OUTPUT = Path(_ptp_config.value('input_a2498d8966'))
FONT_NAME = 'FOT-TsukuBMinPr6-D SDF'
SAMPLE = '的一不国和生日人心夜'
VARIANTS = [('Regular · 400', FONT_DIR / 'ChillJinshuSongCCRegular.otf'), ('Medium · 500（建议）', FONT_DIR / 'ChillJinshuSongCCMedium.otf'), ('Bold · 700', FONT_DIR / 'ChillJinshuSongCCBold.otf')]

def make_game_glyph(char: str, font_data: dict, atlas: Image.Image, characters: dict, glyphs: dict, target: int) -> Image.Image:
    character = characters[ord(char)]
    glyph = glyphs[character['m_GlyphIndex']]
    assert glyph['m_Index'] == character['m_GlyphIndex']
    rect = glyph['m_GlyphRect']
    x, y, width, height = (rect['m_X'], rect['m_Y'], rect['m_Width'], rect['m_Height'])
    sdf = atlas.crop((x, atlas.height - (y + height), x + width, atlas.height - y)).getchannel('A')
    scale = min(target / width, target / height)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    sdf = sdf.resize(size, Image.Resampling.LANCZOS)
    coverage = sdf.point(lambda value: max(0, min(255, round((value - 120) * 255 / 20))))
    mask = Image.new('L', (target, target), 0)
    mask.paste(coverage, ((target - size[0]) // 2, (target - size[1]) // 2))
    return mask

def make_font_glyph(char: str, font: ImageFont.FreeTypeFont, target: int) -> Image.Image:
    supersample = 3
    canvas = Image.new('L', (target * supersample, target * supersample), 0)
    draw = ImageDraw.Draw(canvas)
    draw.text((target * supersample // 2, target * supersample // 2), char, font=font, fill=255, anchor='mm')
    return canvas.resize((target, target), Image.Resampling.LANCZOS)

def paint_with_material(mask: Image.Image, target: int) -> Image.Image:
    layer = Image.new('RGBA', (target, target), (0, 0, 0, 0))
    expanded = mask.filter(ImageFilter.MaxFilter(3))
    shadow = Image.new('RGBA', (target, target), (76, 83, 96, 0))
    shadow.putalpha(expanded.point(lambda value: round(value * 0.28)))
    shifted = Image.new('RGBA', (target, target), (0, 0, 0, 0))
    shifted.alpha_composite(shadow, (1, 1))
    layer.alpha_composite(shifted)
    foreground = Image.new('RGBA', (target, target), (25, 34, 49, 0))
    foreground.putalpha(mask)
    layer.alpha_composite(foreground)
    return layer

def main() -> None:
    env = UnityPy.load(str(FONT_BUNDLE))
    objects = {obj.path_id: obj for obj in env.objects}
    font_obj = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '') == FONT_NAME))
    font_data = font_obj.read_typetree()
    atlas = objects[font_data['m_AtlasTextures'][0]['m_PathID']].read().image
    characters = {entry['m_Unicode']: entry for entry in font_data['m_CharacterTable']}
    glyphs = {entry['m_Index']: entry for entry in font_data['m_GlyphTable']}
    title_font = ImageFont.truetype(str(LABEL_FONT), 30)
    subtitle_font = ImageFont.truetype(str(LABEL_FONT), 17)
    row_font = ImageFont.truetype(str(LABEL_FONT), 16)
    detail_font = ImageFont.truetype(str(LABEL_FONT), 14)
    code_font = ImageFont.truetype(str(LABEL_FONT), 12)
    sample_font = ImageFont.truetype(str(LABEL_FONT), 20)
    target = 92
    row_top = 150
    row_height = 106
    label_x = 42
    grid_x = 354
    cell_width = 132
    width = 1720
    height = 618
    image = Image.new('RGB', (width, height), (248, 247, 244))
    draw = ImageDraw.Draw(image)
    draw.text((label_x, 20), '原版与寒蝉锦书宋 · 十字对比', font=title_font, fill=(31, 41, 55))
    draw.text((label_x, 65), '同列为同一字符；左侧原版字形取自游戏 SDF 图集，右侧为寒蝉锦书宋 CC 的实际字库字形。', font=subtitle_font, fill=(71, 85, 105))
    for index, char in enumerate(SAMPLE):
        x = grid_x + index * cell_width
        draw.text((x + cell_width // 2, 119), char, font=sample_font, fill=(55, 65, 81), anchor='mm')
        draw.text((x + cell_width // 2, 139), f'U+{ord(char):04X}', font=code_font, fill=(113, 124, 140), anchor='mm')
    rows = [(f'原版游戏：{FONT_NAME}', 'Demi · TMP 60 pt', None), ('寒蝉锦书宋 CC', 'Regular · 400', ImageFont.truetype(str(VARIANTS[0][1]), target * 3)), ('寒蝉锦书宋 CC', 'Medium · 500（建议）', ImageFont.truetype(str(VARIANTS[1][1]), target * 3)), ('寒蝉锦书宋 CC', 'Bold · 700', ImageFont.truetype(str(VARIANTS[2][1]), target * 3))]
    for row_index, (heading, detail, candidate_font) in enumerate(rows):
        y = row_top + row_index * row_height
        draw.rounded_rectangle((label_x, y, width - 42, y + row_height - 8), radius=11, fill=(255, 255, 255), outline=(224, 226, 229), width=1)
        draw.text((label_x + 14, y + 23), heading, font=row_font, fill=(31, 41, 55))
        draw.text((label_x + 14, y + 51), detail, font=detail_font, fill=(100, 116, 139))
        for index, char in enumerate(SAMPLE):
            if candidate_font is None:
                mask = make_game_glyph(char, font_data, atlas, characters, glyphs, target)
            else:
                mask = make_font_glyph(char, candidate_font, target)
            rendered = paint_with_material(mask, target)
            x = grid_x + index * cell_width + (cell_width - target) // 2
            image.paste(rendered, (x, y + 4), rendered)
    draw.text((label_x, 584), '本机寒蝉锦书宋 CC 字体文件为 v1.7，随附 SIL OFL 1.1 授权；预览沿用原材质下层效果作近似渲染，不是游戏截图。', font=detail_font, fill=(100, 116, 139))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUTPUT)
    print(f'{OUTPUT}\t{image.size}\t{len(SAMPLE)} glyphs')
if __name__ == '__main__':
    main()
