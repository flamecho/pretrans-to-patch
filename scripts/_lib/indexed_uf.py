"""Independent glyph readback for a guarded UF subset.

Format: little-endian UTF-8-key UF, half-open ranges, 8-byte glyph records,
high-nibble-first 4bpp pixels, row stride rounded to eight pixels. No writer is
provided: use a proven title adapter to preserve font headers, metrics/footer.
"""
import struct


def decode_glyph(data, char):
    """Return a Pillow RGBA image from the actual indexed UF glyph record."""
    from PIL import Image
    if len(char) != 1 or len(data) < 104 or data[:2] != b'UF':
        raise ValueError('expected one character and little-endian UF data')
    nr, = struct.unpack_from('<H', data, 2)
    count, = struct.unpack_from('<I', data, 4)
    end, ranges, entries, pixels = struct.unpack_from('<4I', data, 16)
    if not (104 <= ranges <= entries <= pixels <= end <= len(data)):
        raise ValueError('invalid UF extents')
    if entries != ranges + nr * 12 or pixels != entries + count * 8:
        raise ValueError('unsupported range/glyph table layout')
    key = int.from_bytes(char.encode('utf-8'), 'big')
    index = None
    for n in range(nr):
        start, stop, first = struct.unpack_from('<III', data, ranges + n * 12)
        if not start < stop or first + stop - start > count:
            raise ValueError('invalid UF lookup range')
        if start <= key < stop:
            if index is not None:
                raise ValueError('overlapping UF lookup ranges')
            index = first + key - start
    if index is None:
        raise KeyError(char)
    width, height, length, offset = struct.unpack_from('<BBHI', data, entries + index * 8)
    stride = (width + 7) // 8 * 8
    if not width or not height or length != stride * height // 2 or pixels + offset + length > end:
        raise ValueError('unsupported glyph dimensions/payload')
    raw = data[pixels + offset:pixels + offset + length]
    palette = [tuple(data[40 + i * 4:44 + i * 4]) for i in range(16)]
    output = Image.new('RGBA', (width, height))
    dest = output.load()
    for y in range(height):
        for x in range(width):
            byte = raw[(y * stride + x) // 2]
            dest[x, y] = palette[byte >> 4 if x % 2 == 0 else byte & 15]
    return output
