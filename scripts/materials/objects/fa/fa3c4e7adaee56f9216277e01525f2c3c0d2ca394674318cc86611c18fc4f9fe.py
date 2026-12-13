import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_3c7c9aac26'))
from revision_common import *
from verify_complete_fonts import tile_bytes
from native_font_preview import read_rows, rectangle, key
import gzip, struct, texture2ddecoder
from PIL import Image, ImageDraw, ImageFont

def main():
    rows = json.loads(gzip.decompress((WORK / 'wrapped-reviewed-messages.json.gz').read_bytes()))
    audit = json.loads(gzip.decompress((WORK / 'layout-audit.json.gz').read_bytes()))
    selected = []
    for test in (lambda r: '&' in r['frozen'] and r['wrapped'].count('\\') == 2, lambda r: '#' in r['frozen'] and r['wrapped'].count('\\') >= 1, lambda r: 'Ａ' in r['frozen'] or 'Ｆ' in r['frozen'], lambda r: r['wrapped'].count('\\') == 2 and '&' not in r['frozen']):
        selected.append(next((r for r in rows if test(r))))
    font_path = Path(_ptp_config.value('input_47ee607f7b'))
    heading = ImageFont.truetype(str(font_path), 20)
    atlas = (WORK / 'full_fonts/FONT.DDS').read_bytes()
    mapping = read_rows(WORK / 'full_fonts/KERNING.BIN')
    cache = {}

    def glyph(c):
        if c not in cache:
            r = mapping[key(c)]
            rect = rectangle(r)
            w, h = struct.unpack_from('<HH', r, 8)
            rgba = texture2ddecoder.decode_bc3(tile_bytes(atlas, rect), rect[2] - rect[0], rect[3] - rect[1])
            image = Image.frombytes('RGBA', (rect[2] - rect[0], rect[3] - rect[1]), rgba, 'raw', 'BGRA')
            cache[c] = (image.resize((w, h), Image.Resampling.BILINEAR), w, h)
        return cache[c]

    def paint(text, name):
        screen = Image.new('RGBA', (960, 544), (28, 31, 40, 255))
        draw = ImageDraw.Draw(screen)
        draw.rectangle((112, 398, 932, 532), outline=(105, 112, 130), width=1)
        x, y = (115, 404)
        color = False
        for c in text.replace('&', name):
            if c == '\\':
                x = 115
                y += 43
                continue
            if c == '#':
                color = not color
                continue
            assert not c.isascii(), ('UNSUPPORTED_ASCII', repr(c))
            image, w, h = glyph(c)
            if color:
                image = image.copy()
                image.putalpha(cache[c][0].getchannel('A'))
                import numpy as np
                a = np.array(image)
                a[:, :, :3] = (a[:, :, :3].astype('float32') * [1, 0.65, 0.65]).astype('uint8')
                image = Image.fromarray(a)
            screen.alpha_composite(image, (x, y))
            x += w - 8
        assert y + 36 <= 544
        return screen.crop((0, 350, 960, 544))
    sheet = Image.new('RGB', (960, 50 + len(selected) * 245), (245, 243, 239))
    d = ImageDraw.Draw(sheet)
    d.text((18, 8), '最终DDS字形检查／原生字距与行距的CPU排字（非运行截图）', font=heading, fill=(25, 25, 25))
    evidence = []
    for i, r in enumerate(selected):
        name = '纮可纮可纮可' if '&' in r['frozen'] else '纮可'
        y = 50 + i * 245
        d.text((18, y), f"页 {r['ordinal']} · {r['file']} · {('六字姓名预算' if '&' in r['frozen'] else '原生控制/字形')}", font=heading, fill=(25, 25, 25))
        screen = paint(r['wrapped'], name)
        sheet.paste(screen, (0, y + 35))
        evidence.append({'ordinal': r['ordinal'], 'text': r['wrapped'], 'name_expansion_for_preview': name, 'runtime_tested': False})
    output = REPORT / 'previews/final-dds-layout-check.png'
    sheet.save(output)
    save(REPORT / 'final-dds-layout-preview.json', {'image': str(output), 'image_sha256': sha(output.read_bytes()), 'samples': evidence})
    print(output)
if __name__ == '__main__':
    main()
