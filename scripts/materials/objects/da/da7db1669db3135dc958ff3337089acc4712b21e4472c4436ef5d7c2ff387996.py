"""Title-local LFD descriptors and PSP GIM readback for original-font previews."""
from pathlib import Path
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent / 'pydeps'))
from PIL import Image
WORK = Path(__file__).resolve().parent

def read_gim(data):
    assert data[:12] == b'MIG.00.1PSP\x00'
    assert struct.unpack_from('<H', data, 48)[0] == 4
    hs, unused, fmt, order, width, height, bpp, align = struct.unpack_from('<8H', data, 64)
    assert (hs, fmt, bpp) == (48, 4, 4)
    start = 64 + struct.unpack_from('<I', data, 92)[0]
    row_bytes = ((width + 1) // 2 + align - 1) // align * align
    raw = data[start:start + row_bytes * height]
    assert len(raw) == row_bytes * height
    if order == 1:
        linear = bytearray(len(raw))
        p = 0
        for by in range(0, height, 8):
            for bx in range(0, row_bytes, 16):
                for y in range(8):
                    o = (by + y) * row_bytes + bx
                    linear[o:o + 16] = raw[p:p + 16]
                    p += 16
        raw = bytes(linear)
    else:
        assert order == 0
    palette_block = 48 + struct.unpack_from('<I', data, 52)[0]
    assert struct.unpack_from('<H', data, palette_block)[0] == 5
    palette_start = palette_block + 16 + struct.unpack_from('<I', data, palette_block + 44)[0]
    palette = [tuple(data[palette_start + i * 4:palette_start + i * 4 + 4]) for i in range(16)]
    assert all((len(x) == 4 for x in palette))
    pixels = []
    for y in range(height):
        for x in range(width):
            byte = raw[y * row_bytes + x // 2]
            pixels.append(palette[byte >> 4 * (x % 2) & 15])
    out = Image.new('RGBA', (width, height))
    out.putdata(pixels)
    return (out, {'width': width, 'height': height, 'row_bytes': row_bytes, 'format': fmt, 'order': order, 'pixel_start': start, 'palette_start': palette_start, 'palette': palette})

def inspect_lfd(data):
    assert data[:4] == b'LFD\x00'
    nominal, pages = data[4:6]
    width, height, count = struct.unpack_from('<3H', data, 6)
    names_start = data.index(b'middle_00') if nominal == 16 else data.index(b'small_00')
    records_start = names_start + pages * 32
    records = [struct.unpack_from('<4b4h', data, records_start + i * 12) for i in range(count)]
    assert records_start + count * 12 == len(data)
    return {'nominal': nominal, 'pages': pages, 'width': width, 'height': height, 'count': count, 'names_start': names_start, 'records_start': records_start, 'records': records}

def lookup_index(code):
    """Exact arithmetic in this executable's VA 0xB360, not generic CP932."""
    if code < 256:
        return code
    value = code + 32703 & 65535
    if value <= 8126:
        return value
    value = value - 16449 & 65535
    if value <= 11901:
        return value
    value = value - 2465 & 65535
    if value <= 12844:
        return value
    raise ValueError(f'Unsupported native character code: {code:04x}')

def glyph_record(data, text):
    raw = text.encode('cp932')
    code = int.from_bytes(raw, 'big')
    index = lookup_index(code)
    glyph_id = struct.unpack_from('<H', data, 12 + index * 2)[0]
    font = inspect_lfd(data)
    assert glyph_id < font['count'], (text, hex(code), glyph_id)
    return (glyph_id, font['records'][glyph_id])
if __name__ == '__main__':
    target = WORK / 'native_preview'
    target.mkdir(exist_ok=True)
    for face in ('MIDDLE', 'SMALL'):
        path = WORK / 'decoded/font' / (face + '_00.GIM')
        image, meta = read_gim(path.read_bytes())
        bg = Image.new('RGBA', image.size, (45, 49, 62, 255))
        bg.alpha_composite(image)
        bg.resize((768, 768), Image.Resampling.NEAREST).save(target / (face + '_00.png'))
        print(face, meta)
        data = (WORK / 'decoded/font' / (face + '.HFD')).read_bytes()
        info = inspect_lfd(data)
        print({k: v for k, v in info.items() if k != 'records'})
        print('first_records', info['records'][:12])
