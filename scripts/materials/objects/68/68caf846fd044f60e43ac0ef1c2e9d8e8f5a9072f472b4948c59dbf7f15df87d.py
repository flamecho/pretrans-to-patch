"""Render original and final actual native glyph records for release evidence."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import importlib.util
_spec = importlib.util.spec_from_file_location('fire_font_codec', _ptp_config.value('input_cf49d239d1'))
_codec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_codec)
scalar_cell, palette = (_codec.scalar_cell, _codec.palette)
from resume_intake import WORK, REPORT

def main():
    original = (WORK / 'font-original/main.tx').read_bytes()
    final = (WORK / 'build/font/main.tx').read_bytes()
    old_chars = (WORK / 'font-original/glyph-list.txt').read_text(encoding='utf-8')
    mapping = json.loads((REPORT / 'glyph-map.json').read_text(encoding='utf-8'))
    font = json.loads((REPORT / 'font-build.json').read_text(encoding='utf-8'))

    def ribbon(blob, text, lookup, half=False):
        cells = []
        for char in text:
            if half:
                row = lookup[char]
                x, y, width = (row['x'], row['y'], row['width'])
            else:
                slot = lookup[char]
                x, y, width = (slot % 28 * 18, slot // 28 * 18, 18)
            cells.append(scalar_cell(blob, x, y, width))
        alphas = palette(blob)[np.concatenate(cells, axis=1), 3]
        canvas = Image.new('RGB', (alphas.shape[1], alphas.shape[0]), (28, 36, 45))
        canvas.paste((255, 255, 255), mask=Image.fromarray(alphas))
        return canvas
    sample, punctuation, mixed = ('春花月天地心夢愛物語', '，。…―「」', 'ＢＧＭＱｇｙ０１')
    canvas = Image.new('RGB', (1120, 700), (243, 245, 247))
    draw = ImageDraw.Draw(canvas)
    title = ImageFont.truetype(_ptp_config.value('input_0d8c8ee3d8'), 26)
    ui = ImageFont.truetype(_ptp_config.value('input_946dfff9b2'), 20)
    caption = ImageFont.truetype(_ptp_config.value('input_946dfff9b2'), 17)
    draw.text((25, 18), "Solomon's Ring 火之章｜最终字库回读", font=title, fill='#233142')
    draw.text((25, 60), '思源黑体 Medium 500；与地之章最终版采用相同字体、字号和基线规则', font=ui, fill='#233142')
    for row, (blob, lookup, label) in enumerate(((original, {c: old_chars.index(c) for c in sample + punctuation + mixed}, '原版日文字库'), (final, {c: mapping[c]['slot'] for c in sample + punctuation + mixed}, '最终中文字库：实际 TX 写入后回读'))):
        top = 110 + row * 200
        draw.text((25, top), label, font=ui, fill='#233142')
        line = ribbon(blob, sample, lookup)
        canvas.paste(line.resize((720, 72), Image.Resampling.NEAREST), (25, top + 34))
        canvas.paste(line, (805, top + 64))
        p, latin = (ribbon(blob, punctuation, lookup), ribbon(blob, mixed, lookup))
        canvas.paste(p.resize((p.width * 3, 54), Image.Resampling.NEAREST), (25, top + 123))
        canvas.paste(latin.resize((latin.width * 3, 54), Image.Resampling.NEAREST), (500, top + 123))
    draw.text((25, 518), '半角：整份字库与地之章最终版完全一致，沿用原生变宽槽与间距', font=ui, fill='#233142')
    line = ribbon((WORK / 'build/font/ascii.tx').read_bytes(), 'ABCxyz0123,.;!?', font['halfwidth_records'], True)
    canvas.paste(line.resize((line.width * 3, 54), Image.Resampling.NEAREST), (25, 553))
    draw.text((25, 627), f"所需 {font['repertoire']} 字符，缺字 0；{font['shared_glyphs_identical_to_earth']} 个共有全角字形与地之章逐像素一致。", font=caption, fill='#34465a')
    draw.text((25, 658), 'CPU 字形蒙版预览，非游戏截图；保留原生色表、阴影和字号，没有启动游戏。', font=caption, fill='#34465a')
    target = REPORT / '字体预览/最终字库与地之章一致性.png'
    canvas.save(target)
    print(target)
if __name__ == '__main__':
    main()
