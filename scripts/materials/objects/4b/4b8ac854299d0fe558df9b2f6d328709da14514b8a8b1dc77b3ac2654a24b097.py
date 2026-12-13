from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_4ccc50e769'))
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
sys.path.insert(0, str(AUDIT))
import preview_native_spacing_20261204_r9 as native_preview
SOURCE = WORK / 'plain' / 'font_psb'
OLD = WORK / 'production_fonts_20261204_r6'
SAMPLES = WORK / 'scratch_final_font_cell_samples_20261204_r10'
OUT_DIR = WORK / 'preview' / 'native_spacing_20261204_r10'
OUTPUT = OUT_DIR / '商标符号省略号双破折号_原版与修复后实际步进.png'
CHARS = '™®――……'
SCALE = 4
COLS = (226, 564, 902, 1240)

def folder(root: Path, name: str) -> Path:
    if root == SOURCE:
        return root
    return root / name / 'readback'

def advances(path: Path, name: str) -> list[float]:
    tree, _ = native_preview.matrix.read_font(path, name)
    return [float(tree['code'][char]['width']) for char in CHARS]

def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    label = ImageFont.truetype(str(Path(_ptp_config.value('input_044884c8e0'))), 17)
    title = ImageFont.truetype(str(Path(_ptp_config.value('input_044884c8e0'))), 25)
    row_h = 96
    top = 128
    image = Image.new('RGB', (1645, top + 12 * row_h + 28), '#1e2530')
    draw = ImageDraw.Draw(image)
    draw.text((22, 13), '雅恋 PSP：半角符号、双破折号与省略号的真实字距', font=title, fill='white')
    draw.text((22, 52), '对照“™®――……”：逐字使用原字库记录的 advance；额外字距为0。第四列每格为实际advance放大4倍。', font=label, fill='#d1d9e3')
    draw.text((22, 82), '汉化样本已恢复™/®原步进；破折号与省略号按完整宽度绘制。', font=label, fill='#d1d9e3')
    headings = ('日文原版', '旧汉化字库 r6', '修复样本 r10', '修复样本放大4倍 / advance刻度')
    for x, heading in zip(COLS, headings):
        draw.text((x, 105), heading, font=label, fill='#f2d18c')
    for slot in range(6):
        for variant in range(2):
            row = slot * 2 + variant
            y = top + row * row_h
            name = f'textfont{slot}_16_{variant}'
            sample_report = SAMPLES / name / 'resource_build_report.json'
            if not sample_report.exists():
                raise FileNotFoundError(sample_report)
            draw.text((18, y + 19), f'{slot}号 / 变体{variant}', font=label, fill='#f2d18c')
            draw.text((18, y + 48), CHARS, font=label, fill='#aebed3')
            paths = (SOURCE, OLD, SAMPLES)
            rendered = []
            for col, root in enumerate(paths):
                base = folder(root, name)
                line = native_preview.read_native_line(base, name, CHARS)
                rendered.append(line)
                draw.rectangle((COLS[col], y, COLS[col] + 322, y + 72), fill='#303946')
                image.paste(line, (COLS[col] + 4, y + 25), line)
            zoom = rendered[-1].resize((rendered[-1].width * SCALE, rendered[-1].height * SCALE), Image.Resampling.NEAREST)
            draw.rectangle((COLS[3], y, COLS[3] + 390, y + 72), fill='#303946')
            image.paste(zoom, (COLS[3] + 4, y + 8), zoom)
            step_list = advances(folder(SAMPLES, name), name)
            origin = COLS[3] + 4 + 3 * SCALE
            ruler_y = y + 68
            draw.line((origin, ruler_y, origin + int(sum(step_list) * SCALE), ruler_y), fill='#657489')
            pen = 0.0
            for index in range(len(step_list) + 1):
                tick_x = origin + round(pen * SCALE)
                draw.line((tick_x, ruler_y - 4, tick_x, ruler_y + 2), fill='#9aa9bb')
                if index < len(step_list):
                    pen += step_list[index]
    image.save(OUTPUT)
    print(OUTPUT)
if __name__ == '__main__':
    main()
