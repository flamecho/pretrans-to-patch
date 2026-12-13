"""Natural-size FreeType raster, native FFU palette, separated rounded outline."""
import functools
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

@functools.lru_cache(maxsize=128)
def get_font(path, size):
    return ImageFont.truetype(path, size)

def bake_glyph(char, font_path, width, height, palette, *, raster_size, baseline, embolden=0.25, outline=0.5, outline_gray=0, outline_alpha=255, edge_softness=0.35):
    assert len(char) == 1 and 0 < width < 256 and (0 < height < 256) and (len(palette) == 16)
    scale, pad = (4, 8)
    font = get_font(str(font_path), round(raster_size * scale))
    fill = Image.new('L', ((width + 2 * pad) * scale, (height + 2 * pad) * scale))
    edge = Image.new('L', fill.size)
    x = (pad + (width - raster_size) / 2) * scale
    y = (pad + baseline) * scale
    ImageDraw.Draw(fill).text((x, y), char, font=font, anchor='ls', fill=255, stroke_width=round(embolden * scale), stroke_fill=255)
    ImageDraw.Draw(edge).text((x, y), char, font=font, anchor='ls', fill=255, stroke_width=round((embolden + outline) * scale), stroke_fill=255)
    if edge_softness:
        edge = edge.filter(ImageFilter.GaussianBlur(edge_softness * scale))
    box = (pad * scale, pad * scale, (pad + width) * scale, (pad + height) * scale)
    outside = np.array(edge)
    outside[box[1]:box[3], box[0]:box[2]] = 0
    if outside.max() >= 32:
        yy, xx = np.where(np.asarray(edge) >= 32)
        bounds = (xx.min() / scale - pad, yy.min() / scale - pad, (xx.max() + 1) / scale - pad, (yy.max() + 1) / scale - pad)
        raise ValueError('glyph ink would clip', bounds)
    a = np.array(fill.crop(box).resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    b = np.array(edge.crop(box).resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32) / 255
    outer = np.clip(b - a, 0, 1) * outline_alpha / 255
    alpha = a + outer
    lum = a + outer * outline_gray / 255
    wanted = np.stack([lum, alpha], axis=-1)
    pal = np.asarray(palette, dtype=np.float32) / 255
    colors = np.stack([pal[:, 0] * pal[:, 3], pal[:, 3]], axis=-1)
    costs = ((wanted[:, :, None, :] - colors[None, None, :, :]) ** 2).sum(axis=-1)
    indices = np.argmin(costs, axis=2).astype(np.uint8)
    transparent = next((i for i, c in enumerate(palette) if c[3] == 0))
    indices[alpha < 0.025] = transparent
    stride = (width + 7) // 8 * 8
    pixels = np.full((height, stride), transparent, dtype=np.uint8)
    pixels[:, :width] = indices
    return (pixels[:, ::2] << 4 | pixels[:, 1::2]).tobytes()
