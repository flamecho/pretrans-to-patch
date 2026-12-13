"""Render the ten real FFU glyphs before/after original-font restoration."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from font_format import decode
from PIL import Image, ImageDraw, ImageFont

def main():
    sample = '少女王子物語夢愛希望'
    image = Image.new('RGB', (1320, 1040), '#edf0f4')
    draw = ImageDraw.Draw(image)
    title = ImageFont.truetype(_ptp_config.value('input_201130ee1b'), 27)
    label = ImageFont.truetype(_ptp_config.value('input_201130ee1b'), 20)
    draw.text((20, 12), 'v1.0.0 原补丁字库与修正版对照（实际 FFU 字形，等比例放大）', font=title, fill='#1a2535')
    draw.text((20, 52), '每组上行为 v1.0.0，下行为本次修正版。十个既有字形逐字节相同。非游戏截图。', font=label, fill='#364258')
    y = 95
    checks = []
    for name in ('advfont.ffu', 'font_Normal.ffu', 'sysfont.ffu'):
        original = read_font((TASK / 'v1_0_0_fonts' / name).read_bytes())
        revised = read_font((TASK / 'fonts_final' / name).read_bytes())
        draw.text((20, y), name, font=title, fill='#1a2535')
        y += 37
        scale = 1.25 if name != 'sysfont.ffu' else 2.5
        cell = 105
        row_height = 108
        for caption, font in (('原补丁', original), ('修正版', revised)):
            draw.text((20, y + 32), caption, font=label, fill='#1a2535')
            for index, char in enumerate(sample):
                raster, glyph = decode(font, char)
                reference = original['glyphs'][original['mapping'][utf8key(char)]]
                assert (reference['width'], reference['height'], reference['bytes']) == (glyph['width'], glyph['height'], glyph['bytes'])
                raster = raster.resize((round(raster.width * scale), round(raster.height * scale)), Image.Resampling.NEAREST)
                canvas = Image.new('RGBA', (cell, row_height), '#727987')
                canvas.alpha_composite(raster, ((cell - raster.width) // 2, (row_height - raster.height) // 2))
                image.paste(canvas.convert('RGB'), (150 + index * 112, y))
                checks.append({'font': name, 'row': caption, 'char': char, 'identical': True})
            y += row_height + 6
        y += 17
    result = image.crop((0, 0, 1320, y + 4))
    path = TASK / '原补丁与修正版_三套字库十字对照.png'
    result.save(path)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REPORT_DIR / path.name).write_bytes(path.read_bytes())
    save('ten_glyph_preservation_proof.json', {'sample': sample, 'preview': str(path), 'checks': checks})
    print(str(path))
if __name__ == '__main__':
    main()
