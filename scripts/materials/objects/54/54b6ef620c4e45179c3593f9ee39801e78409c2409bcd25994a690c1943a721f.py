"""Read original GHP resources, retain native font bytes and render source glyphs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_4926b2fba5 as _ptp_config
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
TOOLS = Path(_ptp_config.value('input_80403cd08c'))
SKILL = Path(_ptp_config.value('input_5e4091c2a7'))
sys.path[:0] = [str(TOOLS), str(SKILL)]
from cpk import CPK
from bws_ffu_font import read_uf, write_uf, utf8key
from PIL import Image, ImageDraw, ImageFont

def decode_cell(font, ch):
    w, h, packed = font.glyphs[font.mapping[utf8key(ch)]]
    stride = (w + 7) // 8 * 8
    palette = [tuple(font.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
    indices = bytes((v for byte in packed for v in (byte >> 4, byte & 15)))
    rgba = bytes((v for i in indices for v in (palette[i][2], palette[i][1], palette[i][0], palette[i][3])))
    return Image.frombytes('RGBA', (stride, h), rgba).crop((0, 0, w, h))

def main():
    out = WORK / 'source_fonts'
    out.mkdir(exist_ok=True)
    report = {'fonts': [], 'archives': {}}
    faces = {}
    for archive in ('STORY_01', 'STORY_02', 'SYSTEM'):
        path = WORK / 'resources' / f'{archive}.CPK'
        a = CPK(str(path))
        try:
            report['archives'][archive] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'members': len(a.entries), 'font_members': [e['name'] for e in a.entries if e['name'].lower().endswith(('.ffu', '.ttf', '.otf'))]}
            for e in a.entries:
                if not e['name'].lower().endswith('.ffu'):
                    continue
                blob = a.raw(e)
                font = read_uf(blob)
                assert write_uf(font) == blob, e['name']
                p = out / Path(e['name']).name
                if p.exists():
                    assert p.read_bytes() == blob
                else:
                    p.write_bytes(blob)
                info = {'archive': archive, 'member': e['name'], 'magic': blob[:2].decode(), 'bytes': len(blob), 'sha256': hashlib.sha256(blob).hexdigest(), 'glyphs': len(font.glyphs), 'sizes': dict(Counter((f'{w}x{h}' for w, h, _ in font.glyphs))), 'palette_bgra': [list(font.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)], 'exact_roundtrip': True}
                report['fonts'].append(info)
                faces[p.stem] = font
        finally:
            a.f.close()
    label = ImageFont.truetype(_ptp_config.value('input_9da2bebae6'), 25)
    samples = '少女心物語夢愛希望恋'
    image = Image.new('RGB', (1500, 900), '#26313c')
    d = ImageDraw.Draw(image)
    y = 18
    for name, font in faces.items():
        d.text((18, y), name + ' — 原版实际位图，字格原尺寸与2倍放大', font=label, fill='white')
        y += 40
        for zoom in (1, 2):
            x = 20
            maxh = 0
            for ch in samples:
                if utf8key(ch) not in font.mapping:
                    raise ValueError((name, ch, 'missing sample'))
                cell = decode_cell(font, ch)
                if zoom != 1:
                    cell = cell.resize((cell.width * zoom, cell.height * zoom), Image.Resampling.NEAREST)
                image.paste(cell, (x, y), cell)
                maxh = max(maxh, cell.height)
                x += cell.width + 10
            y += maxh + 22
        y += 30
    image.crop((0, 0, 1500, y + 10)).save(WORK / 'native_fonts.png')
    (WORK / 'source_font_inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for f in report['fonts']:
        print(f['member'], f['glyphs'], f['sizes'], f['sha256'])
    print('preview', WORK / 'native_fonts.png')
if __name__ == '__main__':
    main()
