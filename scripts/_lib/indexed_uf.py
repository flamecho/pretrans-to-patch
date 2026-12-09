"""Independent glyph readback and palette-aware baking for a guarded UF subset.

Format: little-endian UTF-8-key UF, half-open ranges, 8-byte glyph records,
high-nibble-first 4bpp pixels, row stride rounded to eight pixels. No writer is
provided: use a proven title adapter to preserve font headers, metrics/footer.
"""
import math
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


def bake_glyph(char, font_path, width, height, palette, *, raster_size, baseline,
               embolden=0.0, outline=0.0, outline_gray=0, outline_alpha=255):
    """Return packed pixels, rejecting clipped ink rather than stretching it.

    Caller proves palette/channel/renderer semantics and supplies native glyph
    height and intended shared baseline. This uses white fill plus the supplied
    outer-stroke color/alpha; it is not a universal color-font rasterizer.
    Requires Pillow and numpy. It does not change advance metrics or indices.
    """
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont, ImageFilter
    if len(char) != 1 or not (0 < width <= 255 and 0 < height <= 255):
        raise ValueError('invalid character or UF glyph dimensions')
    if len(palette) != 16 or any(len(color) != 4 or any(not 0 <= v <= 255 for v in color) for color in palette):
        raise ValueError('expected sixteen RGBA palette entries')
    if not all(math.isfinite(v) for v in (raster_size, baseline, embolden, outline)):
        raise ValueError('non-finite raster metrics')
    if raster_size <= 0 or min(embolden, outline) < 0 or not 0 <= outline_gray <= 255 or not 0 <= outline_alpha <= 255:
        raise ValueError('invalid raster/stroke settings')
    transparent = next((i for i, color in enumerate(palette) if color[3] == 0), None)
    if transparent is None or not any(color == (255, 255, 255, 255) for color in palette):
        raise ValueError('palette needs transparent blank and opaque white fill')
    scale, pad = 4, 8
    font = ImageFont.truetype(str(font_path), round(raster_size * scale))
    large = Image.new('L', ((width + pad * 2) * scale, (height + pad * 2) * scale))
    x = pad * scale + (width - raster_size) * scale / 2
    y = (pad + baseline) * scale
    ImageDraw.Draw(large).text((x, y), char, font=font, anchor='ls', fill=255,
                               stroke_width=round(embolden * scale), stroke_fill=255)
    radius = round(outline * scale)
    expanded = large.filter(ImageFilter.MaxFilter(radius * 2 + 1))
    box = (pad * scale, pad * scale, (pad + width) * scale, (pad + height) * scale)
    outside = np.asarray(expanded).copy()
    outside[box[1]:box[3], box[0]:box[2]] = 0
    if outside.max() >= 32:
        raise ValueError('meaningful glyph ink would be clipped')
    fill = np.asarray(large.crop(box).resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    edge = np.asarray(expanded.crop(box).resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    stroke = np.clip(edge - fill, 0, 1) * outline_alpha / 255
    alpha = fill + stroke
    lum = fill + stroke * outline_gray / 255
    wanted = np.stack([lum, alpha], axis=-1)
    pal = np.array(palette, dtype=np.float32) / 255
    colors = np.stack([pal[:, 0] * pal[:, 3], pal[:, 3]], axis=-1)
    costs = ((wanted[:, :, None, :] - colors[None, None, :, :]) ** 2).sum(axis=-1)
    indices = np.argmin(costs, axis=2).astype('uint8')
    indices[alpha < 0.025] = transparent
    stride = (width + 7) // 8 * 8
    padded = np.full((height, stride), transparent, dtype='uint8')
    padded[:, :width] = indices
    return bytes(((padded[:, ::2] << 4) | padded[:, 1::2]).flatten())
