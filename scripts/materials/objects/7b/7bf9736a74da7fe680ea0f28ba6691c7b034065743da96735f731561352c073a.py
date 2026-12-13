"""Inspect source FFUs and decode their actual palette pixels for comparison."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK.parent / 'tools'))
from build_bws_patch import CPK
from bws_ffu_font import read_uf, write_uf, utf8key
sys.path.insert(0, _ptp_config.value('input_ee59716c60'))
from _lib.indexed_uf import decode_glyph
SAMPLE = '天地世界王子公主人心'

def main():
    output = WORK / 'font_analysis'
    output.mkdir(exist_ok=True)
    archive = CPK(str(WORK / 'resources/SYSTEM.CPK'))
    rows = []
    try:
        for entry in archive.entries:
            if not entry['name'].lower().endswith('.ffu'):
                continue
            data = archive.raw(entry)
            font = read_uf(data)
            assert write_uf(font) == data
            destination = output / Path(entry['name']).name
            destination.write_bytes(data)
            rows.append({'file': entry['name'], 'sha256': hashlib.sha256(data).hexdigest(), 'glyphs': len(font.glyphs), 'range_count': int.from_bytes(data[2:4], 'little'), 'dimensions': Counter((f'{w}x{h}' for w, h, _ in font.glyphs)).most_common(15), 'palette': [list(font.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)], 'sample_records': {c: font.glyphs[font.mapping[utf8key(c)]][:2] if utf8key(c) in font.mapping else None for c in SAMPLE}})
    finally:
        archive.f.close()
    (output / 'original_fonts.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    image = Image.new('RGB', (1240, 130 + len(rows) * 220), '#f1f1ef')
    draw = ImageDraw.Draw(image)
    label = ImageFont.truetype(_ptp_config.value('input_4cda9a3107'), 23)
    draw.text((28, 20), '原版实际字库 · 同字对比（字格 2 倍最近邻显示）', font=label, fill='#1b2735')
    draw.text((28, 56), '十字：' + SAMPLE + '   ｜   直接解码原字库，不是重新选择日文字体渲染', font=label, fill='#405065')
    for number, row in enumerate(rows):
        data = (output / Path(row['file']).name).read_bytes()
        y = 120 + number * 220
        draw.text((28, y), row['file'] + '  ' + str(row['dimensions'][:2]), font=label, fill='#1b2735')
        strip = Image.new('RGBA', (600, 65), '#737b86')
        x = 8
        for char in SAMPLE:
            tile = decode_glyph(data, char)
            strip.alpha_composite(tile, (x, 4))
            x += tile.width + 4
        image.paste(strip.convert('RGB').resize((1200, 130), Image.Resampling.NEAREST), (20, y + 40))
    image.save(output / 'original_font_contact.png')
    print(json.dumps(rows, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
