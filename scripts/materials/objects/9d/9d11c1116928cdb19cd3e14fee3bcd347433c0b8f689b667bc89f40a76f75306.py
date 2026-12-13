"""Title-specific area-sampled masks for the verified five-level edge palette.

This is a fresh vector raster, not filtering or editing a prior bitmap.
The new palette's entry 3 is translucent; entry 4 is the solid outline.
"""
from functools import lru_cache
import hashlib
from PIL import Image, ImageDraw, ImageFont

class GlyphClippingError(ValueError):
    pass

@lru_cache(maxsize=32)
def face_at(path, size):
    return ImageFont.truetype(path, size)

def bake_smooth(char, path, width, height, palette, *, size=16, baseline=22, outline=1.5, scale=64, x_offset=0, core_saturation=0.55, fill_gamma=0.85):
    pad = 5
    shape = (width + pad * 2, height + pad * 2)
    face = face_at(str(path), round(size * scale))
    advance = face.getlength(char) / scale
    anchor = ((pad + (width - advance) / 2 + x_offset) * scale, (pad + baseline) * scale)
    anchor = tuple((round(value) for value in anchor))
    fill = Image.new('L', tuple((value * scale for value in shape)))
    outer = Image.new('L', fill.size)
    ImageDraw.Draw(fill).text(anchor, char, font=face, anchor='ls', fill=255)
    ImageDraw.Draw(outer).text(anchor, char, font=face, anchor='ls', fill=255, stroke_width=round(outline * scale), stroke_fill=255)
    fill = fill.resize(shape, Image.Resampling.BOX)
    outer = outer.resize(shape, Image.Resampling.BOX)
    fill_coverage = [min(1, value / (255 * core_saturation)) ** fill_gamma for value in range(256)]
    premultiplied = [tuple((channel / 255 * rgba[3] / 255 for channel in rgba[:3])) + (rgba[3] / 255,) for rgba in palette]
    outline_alpha = palette[4][3] / 255
    indices = []
    overflow = []
    for y in range(shape[1]):
        for x in range(shape[0]):
            core = fill_coverage[fill.getpixel((x, y))]
            edge = outer.getpixel((x, y)) / 255
            alpha = core + max(0, edge - core) * outline_alpha
            costs = [sum(((core - p[k]) ** 2 for k in range(3))) / 3 + (alpha - p[3]) ** 2 for p in premultiplied]
            chosen = min(range(16), key=costs.__getitem__)
            inside = pad <= x < pad + width and pad <= y < pad + height
            if not inside and palette[chosen][3]:
                overflow.append((x - pad, y - pad, chosen))
            if inside:
                indices.append(chosen)
    if overflow:
        raise GlyphClippingError(f'{char!r}: {overflow}')
    assert len(indices) == width * height
    assert any((palette[index][3] for index in indices))
    stride = (width + 7) // 8 * 4
    raw = bytearray(stride * height)
    for y in range(height):
        for x in range(width):
            raw[y * stride + x // 2] |= indices[y * width + x] << (4 if x % 2 == 0 else 0)
    return (bytes(raw), {'natural_advance': advance, 'fill_coverage_sha256': hashlib.sha256(fill.tobytes()).hexdigest(), 'outline_coverage_sha256': hashlib.sha256(outer.tobytes()).hexdigest(), 'visible_bounds': Image.frombytes('L', (width, height), bytes((palette[i][3] for i in indices))).getbbox()})
