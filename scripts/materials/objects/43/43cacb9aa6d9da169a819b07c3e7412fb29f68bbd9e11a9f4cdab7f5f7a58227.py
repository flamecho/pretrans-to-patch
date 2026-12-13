from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_764740c6c9 as _ptp_config
import json
from pathlib import Path
import sys
sys.path.insert(0, _ptp_config.value('input_5b0eb54f67'))
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parents[1]
PLAIN = WORK / 'plain' / 'font_psb'
REDUCED = WORK / 'scratch_user_font_replacement_20261203_r7'
THINNED = WORK / 'scratch_user_font_replacement_20261203_r8'
OUT = WORK / 'preview' / 'user_selected_font_preview_20261203_r3'
SHARED = Path(_ptp_config.value('input_bb4cbe1dae'))
SAMPLE = '彩雪晴明和泉道式神字'
SIZE = 24
SCALE = 4
sys.path.insert(0, str(WORK / 'audit'))
import build_user_selected_font_preview as selected_preview
matrix = selected_preview.matrix

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sample_line(folder: Path, name: str) -> Image.Image:
    tree, pages = matrix.read_font(folder, name)
    widths = [max(1, round(float(tree['code'][char]['width']))) for char in SAMPLE]
    line = Image.new('RGBA', (sum(widths), SIZE), (0, 0, 0, 0))
    baseline = round(SIZE * 0.875)
    pen_x = 0
    for char, advance in zip(SAMPLE, widths, strict=True):
        glyph, bitmap = matrix.extract_glyph(tree, pages, char)
        top = baseline - round(float(glyph['b']))
        line.alpha_composite(bitmap, (pen_x, top))
        pen_x += advance
    return line

def render_sheet(scale: int) -> Path:
    label_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 18)
    title_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 24)
    small_font = ImageFont.truetype(str(SHARED / 'LXGWWenKai-Regular.ttf'), 14)
    row_height = SIZE * scale + 34
    variant_header = 30
    slot_header = 38
    slot_height = 2 * (variant_header + 3 * row_height) + 18
    width = 220 + len(SAMPLE) * SIZE * scale + 50
    height = 68 + 2 * (slot_header + slot_height) + 22
    canvas = Image.new('RGB', (width, height), '#151c26')
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 14), f'雅恋 PSP 字库 2 / 5：霞鹜975圆体 400W 描边微调对照（{scale}×查看）', font=title_font, fill='#f4f5f7')
    note = '每行10字：原版 / 仅减描边 / 收细候选；候选均从PSB编译并独立读回。'
    if scale > 1:
        note += ' 放大部分采用最近邻，只用于检查原始像素边缘。'
    draw.text((24, 43), note, font=small_font, fill='#afbdd0')
    y = 72
    for slot in (2, 5):
        draw.rounded_rectangle((14, y, width - 14, y + slot_header + slot_height - 6), radius=8, fill='#202b3b')
        draw.text((24, y + 7), f'字库 {slot}', font=label_font, fill='#f4c978')
        y += slot_header
        for variant in (0, 1):
            draw.text((30, y + 2), f'变体 {variant}', font=small_font, fill='#9fb2ca')
            y += variant_header
            resources = (('原版', PLAIN), ('仅减描边', REDUCED / f'textfont{slot}_{SIZE}_{variant}' / 'readback'), ('收细候选', THINNED / f'textfont{slot}_{SIZE}_{variant}' / 'readback'))
            for label, folder in resources:
                bitmap = sample_line(folder, f'textfont{slot}_{SIZE}_{variant}')
                if scale > 1:
                    bitmap = bitmap.resize((bitmap.width * scale, bitmap.height * scale), Image.Resampling.NEAREST)
                draw.text((30, y + 2), label, font=small_font, fill='#c7d3e2')
                canvas.paste(bitmap, (220, y), bitmap)
                draw.text((220, y + SIZE * scale + 3), SAMPLE, font=small_font, fill='#8294aa')
                y += row_height
        y += 12
    OUT.mkdir(parents=True, exist_ok=True)
    suffix = '原尺寸1x' if scale == 1 else f'{scale}倍最近邻放大'
    output = OUT / f'2_5_霞鹜975圆体400W_字芯与描边微调_{suffix}.png'
    canvas.save(output)
    return output

def main() -> None:
    outputs = [render_sheet(scale) for scale in (1, SCALE)]
    print('\n'.join((str(path) for path in outputs)))
if __name__ == '__main__':
    main()
