"""Read-only native font/style and UI intake for the Alice Toybox PSP project."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import Counter
from pathlib import Path
import hashlib
import json
import re
from PIL import Image, ImageDraw, ImageFont
from pgf_native import PGF
WORK = Path(__file__).resolve().parent
SAMPLE = '星空月夜心恋世界約束'

def decode(data):
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16')
    return data.decode('cp932')

def main():
    decoded = WORK / 'text_audit' / 'decoded_tjs'
    decoded.mkdir(parents=True, exist_ok=True)
    for path in (WORK / 'native_extract' / 'system_tjs').glob('*'):
        (decoded / path.name).write_text(decode(path.read_bytes()), encoding='utf-8')
    image = Image.new('RGB', (1400, 1120), '#eeeeec')
    draw = ImageDraw.Draw(image)
    label = ImageFont.truetype(_ptp_config.value('input_8d09b100be'), 22)
    report = []
    for row, path in enumerate(sorted((WORK / 'native_extract' / 'font').glob('*.PGF'))):
        font = PGF(path)
        strip = Image.new('L', (10 * 20 + 4, 28))
        records = []
        for i, char in enumerate(SAMPLE):
            mask, g = font.raster(char)
            assert mask is not None
            strip.paste(mask, (i * 20 + 2 + g['left'], 21 - g['top']))
            records.append(dict(char=char, **g))
        draw.text((24, row * 270 + 12), f'{path.name} / {font.font_name}', font=label, fill='#161c24')
        enlarged = strip.resize((strip.width * 5, strip.height * 5), Image.Resampling.NEAREST)
        ink = Image.new('RGB', enlarged.size, '#161c24')
        image.paste(ink, (30, row * 270 + 60), enlarged)
        image.paste(Image.new('RGB', strip.size, '#161c24'), (1100, row * 270 + 80), strip)
        report.append({'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'name': font.font_name, 'glyphs': font.ptr_len, 'top_counts': dict(Counter((g['top'] for g in font.glyphs if g))), 'sample': records})
    output = WORK / 'font_preview'
    output.mkdir(exist_ok=True)
    image.save(output / 'original_native_fonts.png')
    (output / 'original_font_metrics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Original native font sheet:', output / 'original_native_fonts.png')
    print('TJS decoded:', len(list(decoded.glob('*'))))
if __name__ == '__main__':
    main()
