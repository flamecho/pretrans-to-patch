from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_3d43b93289'))
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
sys.path.insert(0, str(AUDIT))
import build_font_similarity_matrix as matrix
SOURCE = WORK / 'plain' / 'font_psb'
SAMPLES = WORK / 'scratch_final_font_cell_samples_20261204_r8'
OUT_DIR = WORK / 'preview' / 'native_spacing_20261204_r9'
OUTPUT = OUT_DIR / '原版与汉化字库_游戏实际字距.png'
CHARS = '本日月雪花山人心友体'
LABEL = Path(_ptp_config.value('input_57e75035fc'))
MAGNIFICATION = 4
COL_X = (202, 590, 980)
COL_W = (350, 350, 650)
ROW_H = 108
TOP = 143

def read_native_line(folder: Path, name: str, text: str) -> Image.Image:
    tree, pages = matrix.read_font(folder, name)
    glyphs = []
    total_advance = 0.0
    for char in text:
        glyph, bitmap = matrix.extract_glyph(tree, pages, char)
        if not bitmap.getchannel('A').getbbox():
            raise ValueError(f'Blank glyph: {name}/{char}')
        glyphs.append((glyph, bitmap))
        total_advance += float(glyph['width'])
    margin = 3
    baseline = 23
    width = int(total_advance + margin * 2 + 1)
    height = 38
    line = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    pen_x = float(margin)
    for glyph, bitmap in glyphs:
        top = round(baseline - float(glyph['a']))
        line.alpha_composite(bitmap, (round(pen_x), top))
        pen_x += float(glyph['width'])
    ink = line.getchannel('A').getbbox()
    if ink is None:
        raise ValueError(f'Empty line: {name}/{text}')
    return line.crop((0, ink[1], line.width, ink[3]))

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    label_font = ImageFont.truetype(str(LABEL), 18)
    title_font = ImageFont.truetype(str(LABEL), 27)
    image = Image.new('RGB', (1650, TOP + 12 * ROW_H + 30), '#1e2530')
    draw = ImageDraw.Draw(image)
    draw.text((24, 15), '雅恋 PSP 字库：游戏实际逐字字距', font=title_font, fill='#f2f4f7')
    draw.text((24, 56), '原版与本轮汉化字库样本；同一串10字，前两列按游戏16px坐标显示，右侧汉化字样放大4倍。', font=label_font, fill='#d1d9e3')
    draw.text((24, 84), '逐字从游戏pen位置绘制，下一字位置 = 当前字 advance；原生 spaceX = 0。没有额外加像素或按墨迹收紧。', font=label_font, fill='#d1d9e3')
    draw.text((COL_X[0], 116), '原版日文字库', font=label_font, fill='#f2d18c')
    draw.text((COL_X[1], 116), '汉化字库样本', font=label_font, fill='#f2d18c')
    draw.text((COL_X[2], 116), '汉化字样放大4倍（格线=原生步进）', font=label_font, fill='#f2d18c')
    for slot in range(6):
        for variant in range(2):
            row = slot * 2 + variant
            y = TOP + row * ROW_H
            name = f'textfont{slot}_16_{variant}'
            sample = SAMPLES / name / 'readback'
            report = json.loads((SAMPLES / name / 'resource_build_report.json').read_text(encoding='utf-8-sig'))
            if report['status'] != 'PASS' or not report['native_readback_tree_and_all_atlas_pixels_exact']:
                raise ValueError(f'Sample did not pass independent readback: {name}')
            draw.text((20, y + 14), f'字库{slot} / 变体{variant}', font=label_font, fill='#f2d18c')
            draw.text((20, y + 42), CHARS, font=label_font, fill='#aebed3')
            for x, width in zip(COL_X, COL_W):
                draw.rectangle((x, y, x + width, y + 82), fill='#303946')
            original = read_native_line(SOURCE, name, CHARS)
            chinese = read_native_line(sample, name, CHARS)
            native_y = y + 30
            image.paste(original, (COL_X[0] + 5, native_y), original)
            image.paste(chinese, (COL_X[1] + 5, native_y), chinese)
            magnified = chinese.resize((chinese.width * MAGNIFICATION, chinese.height * MAGNIFICATION), Image.Resampling.NEAREST)
            image.paste(magnified, (COL_X[2] + 5, y + 7), magnified)
            ruler_y = y + 79
            draw.line((COL_X[2] + 5, ruler_y, COL_X[2] + 5 + len(CHARS) * 16 * MAGNIFICATION, ruler_y), fill='#657489')
            for i in range(len(CHARS) + 1):
                tick_x = COL_X[2] + 5 + i * 16 * MAGNIFICATION
                draw.line((tick_x, ruler_y - 4, tick_x, ruler_y + 2), fill='#9aa9bb')
    image.save(OUTPUT)
    manifest = {'status': 'NATIVE_SPACING_READBACK_PREVIEW', 'output': str(OUTPUT), 'characters': CHARS, 'sample_sizes': {'native_pixels': 16, 'right_side_magnification': MAGNIFICATION}, 'native_spacing': {'equation': 'next_pen_x = current_pen_x + glyph.width * font_scale + spaceX', 'spaceX': 0, 'extra_preview_spacing': 0, 'native_evidence': 'audit/native_console_font_metadata_review_20261204.json', 'runtime_gpu_screenshot': False}, 'fonts': [f'textfont{s}_16_{v}' for s in range(6) for v in (0, 1)], 'source_fonts': str(SOURCE), 'compiled_and_independently_read_back_samples': str(SAMPLES)}
    (OUT_DIR / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
