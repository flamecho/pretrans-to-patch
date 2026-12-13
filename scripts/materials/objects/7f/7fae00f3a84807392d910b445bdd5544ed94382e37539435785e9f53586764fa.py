from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import json
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_cfdbbba064'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PIL import Image, ImageDraw, ImageFont
import build_user_selected_font_preview as selected
import repair_final_font_cells_20261204 as repair
WORK = Path(__file__).resolve().parents[1]
SAMPLE_ROOT = WORK / 'scratch_final_font_cell_samples_20261204_r8'
OUT_DIR = WORK / 'preview' / 'font_cell_feedback_20261204_r8'
OUTPUT = OUT_DIR / '16px_字体缩小与字格修复_原版旧版新样本.png'
HAN = '本日月雪花山人心友体'
MARKS = '「」『』。！？…――'
LABEL_FONT = Path(_ptp_config.value('input_c256e28214'))

def strip(folder: Path, name: str, text: str, baseline: int=32) -> Image.Image:
    tree, pages = selected.matrix.read_font(folder, name)
    glyphs = []
    width = 10
    height = 64
    for char in text:
        g, bitmap = selected.matrix.extract_glyph(tree, pages, char)
        if not bitmap.getchannel('A').getbbox():
            raise ValueError(f'Blank comparison glyph: {name}/{char}')
        glyphs.append((g, bitmap))
        width += max(1, round(float(g['width']))) + 1
    layer = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    x = 5
    for g, bitmap in glyphs:
        top = round(baseline - float(g['a']))
        if top < 0 or top + bitmap.height > height:
            raise ValueError(f'Comparison strip clips {name}/{g}')
        layer.alpha_composite(bitmap, (x, top))
        x += max(1, round(float(g['width']))) + 1
    bounds = layer.getchannel('A').getbbox()
    if not bounds:
        raise ValueError(f'Empty comparison strip: {name}/{text}')
    return layer.crop(bounds)

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(str(LABEL_FONT), 18)
    title_font = ImageFont.truetype(str(LABEL_FONT), 26)
    width, height = (1580, 1350)
    image = Image.new('RGB', (width, height), '#1e2530')
    draw = ImageDraw.Draw(image)
    draw.text((24, 12), '雅恋 PSP：16px 正文缩小与字格修复样本', font=title_font, fill='white')
    draw.text((24, 49), '均为原生 CI4 字库编译后独立读回；每行依次为日文原版、旧汉化 r6、本轮 r8。', font=font, fill='#d1d9e3')
    draw.text((24, 74), '上行为10个共用汉字，下行为10个括号/标点/双破折号样字；放大2倍。未写入正式字库或ISO。', font=font, fill='#d1d9e3')
    xcols = (190, 650, 1110)
    versions = ('原版日文', '旧汉化字库 r6', '本轮16px样本 r8')
    for x, label in zip(xcols, versions):
        draw.text((x, 106), label, font=font, fill='#f2d18c')
    backgrounds = {0: '#29313c', 1: '#777b82'}
    for slot in range(6):
        for variant in (0, 1):
            row = slot * 2 + variant
            y = 142 + row * 98
            draw.text((24, y + 21), f'字库 {slot}\u3000变体 {variant}', font=font, fill='#f2d18c')
            name = f'textfont{slot}_16_{variant}'
            folders = (WORK / 'plain' / 'font_psb', WORK / 'production_fonts_20261204_r6' / name / 'readback', SAMPLE_ROOT / name / 'readback')
            cp = json.loads((SAMPLE_ROOT / name / 'resource_build_report.json').read_text(encoding='utf-8-sig'))
            if cp['status'] != 'PASS' or not cp['native_readback_tree_and_all_atlas_pixels_exact']:
                raise ValueError(f'Sample readback did not pass: {name}')
            for col, folder in enumerate(folders):
                han = strip(folder, name, HAN)
                marks = strip(folder, name, MARKS)
                bg = backgrounds[variant]
                draw.rectangle((xcols[col], y, xcols[col] + 430, y + 89), fill=bg)
                han = han.resize((han.width * 2, han.height * 2), Image.Resampling.NEAREST)
                marks = marks.resize((marks.width * 2, marks.height * 2), Image.Resampling.NEAREST)
                image.paste(han, (xcols[col] + 5, y + 2), han)
                image.paste(marks, (xcols[col] + 5, y + 46), marks)
    image.save(OUTPUT)
    manifest = {'status': 'SAMPLE_READBACK_PREVIEW', 'output': str(OUTPUT), 'fonts': [f'textfont{s}_16_{v}' for s in range(6) for v in (0, 1)], 'comparison': list(versions), 'han_characters': HAN, 'punctuation_characters': MARKS, 'source_font_archive': str(WORK / 'production_fonts_20261204_r6'), 'new_sample_root': str(SAMPLE_ROOT), 'runtime_tested': False}
    (OUT_DIR / 'preview_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
