import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFilter, ImageFont
ROOT = Path(_ptp_config.value('input_1f044f9611'))
FONT_BUNDLE = ROOT / _ptp_config.value('input_4ed40966b5')
FONT_DIR = ROOT / '_shared\\fonts\\霞鹜新致宋'
LABEL_FONT = ROOT / '_shared\\fonts\\source-han-sans\\SourceHanSansSC-Regular.otf'
OUTPUT = ROOT / '解析报告\\[NS-JP]Le Mirage Mystique_补译排版_20261203\\原版与霞鹜新致宋_十字对比.png'
FONT_NAME = 'FOT-TsukuBMinPr6-D SDF'
SAMPLE = '的一不国和生日人心夜'
VARIANTS = [('霞鹜新致宋', 'Regular 400 · 官方标准版', FONT_DIR / 'LXGWNeoZhiSong-v1.071.ttf'), ('霞鹜新致宋', 'Regular 400 · Screen 笔画加粗版', FONT_DIR / 'LXGWNeoZhiSongScreen.ttf')]

def original_glyph(char, data, atlas, characters, glyphs, target):
    character = characters[ord(char)]
    glyph = glyphs[character['m_GlyphIndex']]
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

def candidate_glyph(char, font, target):
    supersample = 3
    canvas = Image.new('L', (target * supersample, target * supersample), 0)
    ImageDraw.Draw(canvas).text((target * supersample // 2, target * supersample // 2), char, font=font, fill=255, anchor='mm')
    return canvas.resize((target, target), Image.Resampling.LANCZOS)

def paint_with_material(mask, target):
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

def main():
    env = UnityPy.load(str(FONT_BUNDLE))
    objects = {obj.path_id: obj for obj in env.objects}
    font_obj = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '') == FONT_NAME))
    data = font_obj.read_typetree()
    atlas = objects[data['m_AtlasTextures'][0]['m_PathID']].read().image
    characters = {entry['m_Unicode']: entry for entry in data['m_CharacterTable']}
    glyphs = {entry['m_Index']: entry for entry in data['m_GlyphTable']}
    missing_game = [char for char in SAMPLE if ord(char) not in characters]
    if missing_game:
        raise ValueError(f'Sample absent from the original game font: {missing_game}')
    for heading, detail, path in VARIANTS:
        if not path.is_file():
            raise FileNotFoundError(path)
    title_font = ImageFont.truetype(str(LABEL_FONT), 30)
    subtitle_font = ImageFont.truetype(str(LABEL_FONT), 17)
    row_font = ImageFont.truetype(str(LABEL_FONT), 17)
    detail_font = ImageFont.truetype(str(LABEL_FONT), 14)
    code_font = ImageFont.truetype(str(LABEL_FONT), 12)
    sample_font = ImageFont.truetype(str(LABEL_FONT), 20)
    target = 92
    row_top = 150
    row_height = 112
    label_x = 38
    grid_x = 375
    cell_width = 128
    width = 1700
    height = 535
    image = Image.new('RGB', (width, height), (248, 247, 244))
    draw = ImageDraw.Draw(image)
    draw.text((label_x, 20), '原版与霞鹜新致宋 · 十字对比', font=title_font, fill=(31, 41, 55))
    draw.text((label_x, 65), '同列为同一字符；左侧原版取自游戏 font_jp SDF 图集，右侧为候选字体的实际字形。', font=subtitle_font, fill=(71, 85, 105))
    for index, char in enumerate(SAMPLE):
        x = grid_x + index * cell_width
        draw.text((x + cell_width // 2, 119), char, font=sample_font, fill=(55, 65, 81), anchor='mm')
        draw.text((x + cell_width // 2, 139), f'U+{ord(char):04X}', font=code_font, fill=(113, 124, 140), anchor='mm')
    rows = [('原版游戏', f'{FONT_NAME} · Demi · TMP 60 pt', None), (VARIANTS[0][0], VARIANTS[0][1], ImageFont.truetype(str(VARIANTS[0][2]), target * 3)), (VARIANTS[1][0], VARIANTS[1][1], ImageFont.truetype(str(VARIANTS[1][2]), target * 3))]
    for row_index, (heading, detail, candidate_font) in enumerate(rows):
        y = row_top + row_index * row_height
        draw.rounded_rectangle((label_x, y, width - 38, y + row_height - 8), radius=11, fill=(255, 255, 255), outline=(224, 226, 229), width=1)
        draw.text((label_x + 14, y + 27), heading, font=row_font, fill=(31, 41, 55))
        draw.text((label_x + 14, y + 56), detail, font=detail_font, fill=(100, 116, 139))
        for index, char in enumerate(SAMPLE):
            mask = original_glyph(char, data, atlas, characters, glyphs, target) if candidate_font is None else candidate_glyph(char, candidate_font, target)
            rendered = paint_with_material(mask, target)
            x = grid_x + index * cell_width + (cell_width - target) // 2
            image.paste(rendered, (x, y + 5), rendered)
    draw.text((label_x, 500), '所有十字样字均在原版及两款候选字库中；预览沿用原材质下层效果作近似渲染，不是游戏截图。', font=detail_font, fill=(100, 116, 139))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUTPUT)
    print(f'{OUTPUT}\t{image.size}\t{len(SAMPLE)} glyphs')
if __name__ == '__main__':
    main()
