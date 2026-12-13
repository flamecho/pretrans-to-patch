"""Title-local variable-payload UF reader and native palette raster decoder."""
import _ptp_source_config_2acd589aad as _ptp_config
from pathlib import Path
import struct
from PIL import Image

def utf8key(char):
    return int.from_bytes(char.encode('utf-8'), 'big')

def read_font(raw):
    assert raw[:2] in (b'UF', b'FU')
    endian = '<' if raw[:2] == b'UF' else '>'
    nr = struct.unpack_from(endian + 'H', raw, 2)[0]
    count = struct.unpack_from(endian + 'I', raw, 4)[0]
    end, ranges, table, pixels = struct.unpack_from(endian + '4I', raw, 16)
    assert 32 <= ranges <= table <= pixels <= end <= len(raw)
    assert ranges + nr * 12 == table and table + count * 8 == pixels
    mapping, previous = ({}, 0)
    for at in range(ranges, table, 12):
        start, stop, index = struct.unpack_from(endian + '3I', raw, at)
        assert previous <= start < stop and index + stop - start <= count
        previous = stop
        mapping.update(((value, index + value - start) for value in range(start, stop)))
    assert len(mapping) == count and set(mapping.values()) == set(range(count))
    glyphs, cursor = ([], 0)
    for i in range(count):
        width, height, size, off = struct.unpack_from(endian + 'BBHI', raw, table + i * 8)
        expected = (width + 7) // 8 * 4 * height
        assert off == cursor and pixels + off + size <= end and width and height
        assert size in (expected, expected + 2), (i, width, height, size, expected)
        glyphs.append({'width': width, 'height': height, 'bytes': raw[pixels + off:pixels + off + size], 'record_offset': table + i * 8, 'pixel_offset': pixels + off, 'pixel_bytes': expected, 'extra_bytes': size - expected})
        cursor += size
    assert pixels + cursor == end
    prefix = raw[32:ranges]
    assert len(prefix) == 1032 and prefix[:3] == b'\x03\x10\x01'
    palette = [tuple(prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
    return {'raw': raw, 'endian': endian, 'mapping': mapping, 'glyphs': glyphs, 'palette': palette, 'transparent_index': prefix[3], 'prefix': prefix, 'footer': raw[end:]}

def decode(font, char, *, encoding='utf-8'):
    key = int.from_bytes(char.encode(encoding), 'big')
    glyph = font['glyphs'][font['mapping'][key]]
    stride = (glyph['width'] + 7) // 8 * 8
    indices = [nibble for value in glyph['bytes'][:glyph['pixel_bytes']] for nibble in (value >> 4, value & 15)]
    assert all((r == g == b for r, g, b, alpha in font['palette']))
    out = Image.new('RGBA', (stride, glyph['height']))
    out.putdata([font['palette'][i] for i in indices])
    return (out.crop((0, 0, glyph['width'], glyph['height'])), glyph)

def native_sample(work):
    from PIL import ImageDraw, ImageFont
    sample = '少女王子物語夢愛希望'
    output = Image.new('RGB', (1040, 540), '#e5e7eb')
    draw = ImageDraw.Draw(output)
    label = ImageFont.truetype(_ptp_config.value('input_d396e1f8a1'), 22)
    y = 10
    for path in sorted((work / 'original_fonts').glob('*.ffu')):
        font = read_font(path.read_bytes())
        encoding = 'utf-8' if utf8key('少') in font['mapping'] else 'cp932'
        draw.text((14, y), path.name + ' | ' + encoding + ' | native palette / original glyphs', font=label, fill='#111827')
        y += 40
        pen = 20
        max_h = 0
        for char in sample:
            image, glyph = decode(font, char, encoding=encoding)
            bg = Image.new('RGBA', image.size, '#6b7280')
            bg.alpha_composite(image)
            output.paste(bg.convert('RGB'), (pen, y))
            pen += glyph['width']
            max_h = max(max_h, glyph['height'])
        y += max_h + 35
    output = output.crop((0, 0, 1040, min(y, 540)))
    dest = work / 'font_previews/原字库_十字初检.png'
    dest.parent.mkdir(exist_ok=True)
    output.save(dest)
    print(str(dest))
if __name__ == '__main__':
    native_sample(Path(__file__).resolve().parent)
