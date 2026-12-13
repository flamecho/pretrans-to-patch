raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from pathlib import Path
import json, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
sys.path.insert(0, _ptp_config.value('input_e19b568297'))
from shini_font_layout import baseline_glyph, typography
from distortedcode_font import configure, glyph_index, glyph_box
root = Path(_ptp_config.value('input_2c0bc56165'))
configure(root / 'source')
raw = (root / 'source' / 'FONTMARU.bin').read_bytes()
assert raw[:3] == bytes((0, 1, 1)) and len(raw) == 18 + 1024 + 5600 * 3200
palette = np.frombuffer(raw[18:1042], dtype=np.uint8).reshape(256, 4)
assert all((palette[i].tolist() == [255, 255, 255, i] for i in range(256)))
source = np.frombuffer(raw[1042:], dtype=np.uint8).reshape(3200, 5600)
source = np.flipud(source)
font_dir = Path(_ptp_config.value('input_93d96ceed3'))
font_paths = {'思源宋体 SC Regular 400': font_dir / 'SourceHanSerifSC_2.003R' / 'SourceHanSerifSC-Regular.otf', '思源宋体 SC Medium 500': font_dir / 'SourceHanSerifSC_2.003R' / 'SourceHanSerifSC-Medium.otf', '旧包参考：霞鹜文楷 400': font_dir / 'LXGWWenKai-Regular.ttf'}
pairs = [('私', '我'), ('愛', '爱'), ('心', '心'), ('夢', '梦'), ('誰', '谁'), ('闇', '暗'), ('彼', '他'), ('過', '过'), ('何', '何'), ('時', '时')]
fonts = {}
font_metadata = {}
for label, path in font_paths.items():
    with TTFont(path) as ttf:
        cmap = ttf.getBestCmap()
        weight = ttf['OS/2'].usWeightClass
        absent = sorted({zh for _, zh in pairs if ord(zh) not in cmap})
        if absent:
            raise RuntimeError(f'{label} missing sample glyphs: {absent}')
        font_metadata[label] = {'path': str(path), 'weight_class': weight, 'size_px': 46, 'cell_px': 50, 'metric': typography(str(path), 46)}
    fonts[label] = ImageFont.truetype(str(path), 46)
scale = 3
cell = 50
margin = 30
row_h = cell * scale + 66
label_col = 140
col_w = cell * scale + 34
width = margin * 2 + label_col + len(fonts) * col_w
height = margin * 2 + 90 + len(pairs) * row_h + 70
canvas = Image.new('RGB', (width, height), (248, 247, 244))
draw = ImageDraw.Draw(canvas)
ui_font = ImageFont.truetype(_ptp_config.value('input_491cda74b7'), 19)
small_font = ImageFont.truetype(_ptp_config.value('input_491cda74b7'), 15)
title_font = ImageFont.truetype(_ptp_config.value('input_491cda74b7'), 25)
draw.text((margin, margin), 'DistortedCode 原版字库与简体中文替代字库（10 字样张）', font=title_font, fill=(28, 31, 36))
draw.text((margin, margin + 38), '原版取自 FONTMARU 的实际 50×50 字格；放大仅为查看像素。替代字按 46px 栅格绘入 50×50 字格。', font=small_font, fill=(74, 77, 82))
orig_x = margin + label_col
header_y = margin + 78
draw.text((orig_x + cell * scale // 2, header_y), '游戏原版 TGA', font=ui_font, fill=(34, 37, 42), anchor='mm')
colx = orig_x + col_w
for label in fonts:
    draw.text((colx + cell * scale // 2, header_y), label, font=small_font, fill=(34, 37, 42), anchor='mm')
    colx += col_w
for r, (jp, zh) in enumerate(pairs):
    yy = header_y + 34 + r * row_h
    draw.text((margin, yy + cell * scale // 2), f'{jp} → {zh}', font=ui_font, fill=(40, 44, 49), anchor='lm')
    code = int.from_bytes(jp.encode('cp932'), 'big')
    index = glyph_index(code)
    x0, y0, x1, y1 = glyph_box(index)
    original = Image.fromarray(source[y0:y1, x0:x1], 'L')
    original_rgba = Image.new('RGBA', (cell, cell), (30, 32, 36, 0))
    original_rgba.putalpha(original)
    original_rgb = Image.new('RGB', (cell, cell), (248, 247, 244))
    original_rgb.paste((30, 32, 36), (0, 0, cell, cell), original)
    xx = orig_x
    canvas.paste(original_rgb.resize((cell * scale, cell * scale), Image.Resampling.NEAREST), (xx, yy))
    draw.rectangle((xx, yy, xx + cell * scale - 1, yy + cell * scale - 1), outline=(205, 202, 194), width=1)
    xx += col_w
    glyph_infos = {}
    for label, font in fonts.items():
        tile, info = baseline_glyph(font, zh, cell=50, sample_width=50, details=True)
        target = Image.new('RGB', (cell, cell), (248, 247, 244))
        target.paste((30, 32, 36), (0, 0, cell, cell), tile)
        canvas.paste(target.resize((cell * scale, cell * scale), Image.Resampling.NEAREST), (xx, yy))
        draw.rectangle((xx, yy, xx + cell * scale - 1, yy + cell * scale - 1), outline=(205, 202, 194), width=1)
        glyph_infos[label] = {'advance': info['advance'], 'ink_box': info['ink_box'], 'reference_ink': info['reference_ink'], 'baseline': info['baseline']}
        xx += col_w
    if r < len(pairs) - 1:
        draw.line((margin, yy + cell * scale + 16, width - margin, yy + cell * scale + 16), fill=(229, 226, 219), width=1)
    font_metadata.setdefault('paired_samples', []).append({'source': jp, 'replacement': zh, 'source_cp932': f'{code:04X}', 'source_glyph_index': index, 'source_ink_box': original.getbbox(), 'targets': glyph_infos})
foot_y = height - margin - 38
draw.text((margin, foot_y), '对照用于看字形轮廓，不表示逐字词义；原版贴图保存灰阶覆盖率，样张以同色填充便于比较。', font=small_font, fill=(80, 82, 85))
out = root / 'font_preview' / 'font_comparison_10glyphs.png'
canvas.save(out)
(root / 'font_preview' / 'font_comparison_10glyphs.json').write_text(json.dumps(font_metadata, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'image': str(out), 'metadata': str(root / 'font_preview' / 'font_comparison_10glyphs.json'), 'font_metadata': font_metadata}, ensure_ascii=False))
