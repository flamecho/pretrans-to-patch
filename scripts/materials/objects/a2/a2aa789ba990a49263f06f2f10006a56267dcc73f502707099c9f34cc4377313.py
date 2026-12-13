from pathlib import Path
import UnityPy
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from make_lxgw_xinzhisong_comparison import FONT_BUNDLE, FONT_DIR, FONT_NAME, LABEL_FONT, OUTPUT, SAMPLE, original_glyph, paint_with_material
OUTPUT = OUTPUT.with_name('原版与霞鹜新致宋Screen_加粗量级预览.png')
SCREEN_FONT = FONT_DIR / 'LXGWNeoZhiSongScreen.ttf'

def candidate_glyph(char, font, target, supersample, dilation_size):
    canvas = Image.new('L', (target * supersample, target * supersample), 0)
    ImageDraw.Draw(canvas).text((target * supersample // 2, target * supersample // 2), char, font=font, fill=255, anchor='mm')
    if dilation_size > 1:
        canvas = canvas.filter(ImageFilter.MaxFilter(dilation_size))
    return canvas.resize((target, target), Image.Resampling.LANCZOS)

def main():
    env = UnityPy.load(str(FONT_BUNDLE))
    objects = {obj.path_id: obj for obj in env.objects}
    font_obj = next((obj for obj in env.objects if obj.type.name == 'MonoBehaviour' and (obj.peek_name() or '') == FONT_NAME))
    data = font_obj.read_typetree()
    atlas = objects[data['m_AtlasTextures'][0]['m_PathID']].read().image
    characters = {entry['m_Unicode']: entry for entry in data['m_CharacterTable']}
    glyphs = {entry['m_Index']: entry for entry in data['m_GlyphTable']}
    if not SCREEN_FONT.is_file():
        raise FileNotFoundError(SCREEN_FONT)
    for char in SAMPLE:
        if ord(char) not in characters:
            raise ValueError(f'Sample absent from original game font: {char!r}')
    title_font = ImageFont.truetype(str(LABEL_FONT), 30)
    subtitle_font = ImageFont.truetype(str(LABEL_FONT), 17)
    row_font = ImageFont.truetype(str(LABEL_FONT), 17)
    detail_font = ImageFont.truetype(str(LABEL_FONT), 14)
    code_font = ImageFont.truetype(str(LABEL_FONT), 12)
    sample_font = ImageFont.truetype(str(LABEL_FONT), 20)
    target = 92
    supersample = 4
    screen_font = ImageFont.truetype(str(SCREEN_FONT), target * supersample)
    rows = [('原版游戏', f'{FONT_NAME} · Demi · TMP 60 pt', None, 0), ('霞鹜新致宋 Screen', '官方 Screen · Regular 400 · 原始笔画', screen_font, 1), ('霞鹜新致宋 Screen', '填充字形加粗约 +0.5 px（预览尺寸）', screen_font, 5), ('霞鹜新致宋 Screen', '填充字形加粗约 +1.0 px（预览尺寸）', screen_font, 9)]
    label_x = 38
    grid_x = 375
    cell_width = 128
    row_top = 150
    row_height = 111
    width = 1700
    height = 635
    image = Image.new('RGB', (width, height), (248, 247, 244))
    draw = ImageDraw.Draw(image)
    draw.text((label_x, 20), '原版与霞鹜新致宋 Screen · 加粗量级预览', font=title_font, fill=(31, 41, 55))
    draw.text((label_x, 65), '同列对应同一字符；比较原版字形、Screen 原始效果及两档填充加粗。', font=subtitle_font, fill=(71, 85, 105))
    for index, char in enumerate(SAMPLE):
        x = grid_x + index * cell_width
        draw.text((x + cell_width // 2, 119), char, font=sample_font, fill=(55, 65, 81), anchor='mm')
        draw.text((x + cell_width // 2, 139), f'U+{ord(char):04X}', font=code_font, fill=(113, 124, 140), anchor='mm')
    for row_index, (heading, detail, candidate_font, dilation_size) in enumerate(rows):
        y = row_top + row_index * row_height
        draw.rounded_rectangle((label_x, y, width - 38, y + row_height - 8), radius=11, fill=(255, 255, 255), outline=(224, 226, 229), width=1)
        draw.text((label_x + 14, y + 24), heading, font=row_font, fill=(31, 41, 55))
        draw.text((label_x + 14, y + 54), detail, font=detail_font, fill=(100, 116, 139))
        for index, char in enumerate(SAMPLE):
            mask = original_glyph(char, data, atlas, characters, glyphs, target) if candidate_font is None else candidate_glyph(char, candidate_font, target, supersample, dilation_size)
            rendered = paint_with_material(mask, target)
            x = grid_x + index * cell_width + (cell_width - target) // 2
            image.paste(rendered, (x, y + 5), rendered)
    draw.text((label_x, 600), '原版字形取自游戏 SDF 图集；加粗为填充字形扩张，不额外添加描边。材质下层效果作近似渲染，不是游戏截图。', font=detail_font, fill=(100, 116, 139))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    image.save(OUTPUT)
    print(f'{OUTPUT}\t{image.size}\t{len(SAMPLE)} glyphs')
if __name__ == '__main__':
    main()
