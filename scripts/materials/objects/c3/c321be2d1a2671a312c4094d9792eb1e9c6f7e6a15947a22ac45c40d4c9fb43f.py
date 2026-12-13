"""Shinobi v5 white-fill adjustment; native alpha freezes outlined faces.

The prior written UF pixels are the outline baseline. Do not use this adapter
for an arbitrary palette or as a replacement for the source rasterizer.
"""
from functools import lru_cache
from pathlib import Path
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

@lru_cache(maxsize=8)
def vector_face(path, pixel_size):
    return ImageFont.truetype(path, pixel_size)

def fill_mask(char, font_path, width, height, raster_size, baseline, embolden, vertical_extra=0.0):
    """Match the prior fourfold natural-advance raster origin, without outline."""
    scale = 4
    font = vector_face(str(Path(font_path)), round(raster_size * scale))
    stroke = round(embolden * scale)
    vertical_radius = round(vertical_extra * scale)
    x = (width - font.getlength(char) / scale) / 2
    bbox = font.getbbox(char, anchor='ls', stroke_width=stroke)
    extent = (x + bbox[0] / scale, baseline + (bbox[1] - vertical_radius) / scale, x + bbox[2] / scale, baseline + (bbox[3] + vertical_radius) / scale)
    pad = max(8, math.ceil(max(-extent[0], -extent[1], extent[2] - width, extent[3] - height, 0)) + 2)
    mask = Image.new('L', ((width + pad * 2) * scale, (height + pad * 2) * scale))
    draw = ImageDraw.Draw(mask)
    for dy in range(-vertical_radius, vertical_radius + 1):
        draw.text(((pad + x) * scale, (pad + baseline) * scale + dy), char, font=font, anchor='ls', fill=255, stroke_width=stroke, stroke_fill=255)
    box = (pad * scale, pad * scale, (pad + width) * scale, (pad + height) * scale)
    outside = np.asarray(mask).copy()
    outside[box[1]:box[3], box[0]:box[2]] = 0
    assert outside.max() < 32, ('white fill clipped', char, extent, (width, height))
    return np.asarray(mask.crop(box).resize((width, height), Image.Resampling.LANCZOS))

def indices_of(glyph):
    stride = (glyph['width'] + 7) // 8 * 8
    raw = np.frombuffer(glyph['bytes'][:glyph['pixel_bytes']], dtype=np.uint8)
    packed = raw.reshape(glyph['height'], stride // 2)
    indices = np.empty((glyph['height'], stride), dtype=np.uint8)
    indices[:, ::2], indices[:, 1::2] = (packed >> 4, packed & 15)
    return indices

def thicken_white(char, font, cfg, face, embolden):
    key = int.from_bytes(char.encode('utf-8'), 'big')
    glyph = font['glyphs'][font['mapping'][key]]
    default_key = int.from_bytes('少'.encode('utf-8'), 'big')
    default = font['glyphs'][font['mapping'][default_key]]
    width, height = (glyph['width'], glyph['height'])
    draw_width = width if cfg['native'] == 'sysfont.ffu' and char in '—…' else max(width, default['width'])
    directional_dash = cfg['native'] == 'sysfont.ffu' and char == '—'
    horizontal_stroke = 0.5 if directional_dash else embolden
    vertical_extra = max(0.0, embolden - horizontal_stroke) if directional_dash else 0.0
    mask = fill_mask(char, face, draw_width, height, cfg['raster_size'], cfg['baseline'], horizontal_stroke, vertical_extra)
    cropped_fringe = mask[:, width:]
    fringe_max = int(cropped_fringe.max()) if cropped_fringe.size else 0
    assert fringe_max < 7, ('white ink lost by native crop', char, fringe_max)
    mask = mask[:, :width]
    before = indices_of(glyph)
    after = before.copy()
    pal = np.asarray(font['palette'], dtype=np.int32)
    assert (pal[:, :3] == pal[:, 0, None]).all()
    rgba = pal[before[:, :width]]
    old_white = rgba[:, :, 0] * rgba[:, :, 3] / 255
    if cfg['outline']:
        opaque = np.flatnonzero(pal[:, 3] == 255)
        wanted = np.maximum(old_white, mask)
        costs = np.abs(wanted[:, :, None] - pal[opaque, 0])
        costs[pal[opaque, 0] < rgba[:, :, 0, None]] = np.inf
        chosen = opaque[np.argmin(costs, axis=2)].astype(np.uint8)
        region = after[:, :width]
        region[rgba[:, :, 3] == 255] = chosen[rgba[:, :, 3] == 255]
    else:
        pal_white = pal[:, 0] * pal[:, 3] / 255
        target = np.stack((mask, mask), axis=-1)
        colors = np.stack((pal_white, pal[:, 3]), axis=-1)
        costs = ((target[:, :, None, :] - colors[None, None, :, :]) ** 2).sum(axis=-1)
        costs[(pal_white < old_white[:, :, None]) | (pal[:, 3] < rgba[:, :, 3, None])] = np.inf
        after[:, :width] = np.argmin(costs, axis=2).astype(np.uint8)
    updated = pal[after[:, :width]]
    new_white = updated[:, :, 0] * updated[:, :, 3] / 255
    changed = np.any(updated != rgba, axis=2)
    assert (new_white >= old_white).all()
    assert (updated[:, :, 3] >= rgba[:, :, 3]).all()
    if cfg['outline']:
        assert np.array_equal(updated[:, :, 3], rgba[:, :, 3])
        assert not changed[rgba[:, :, 3] < 255].any()
        assert (updated[:, :, 0] >= rgba[:, :, 0]).all()
    assert np.array_equal(after[:, width:], before[:, width:])
    pixels = (after[:, ::2] << 4 | after[:, 1::2]).tobytes()
    proof = {'char': char, 'cell': [width, height], 'draw_width': draw_width, 'fill_embolden_before': cfg['embolden'], 'fill_embolden_after': embolden, 'changed_pixels': int(changed.sum()), 'white_coverage_before': float(old_white.sum() / 255), 'white_coverage_after': float(new_white.sum() / 255), 'alpha_changed_pixels': int((updated[:, :, 3] != rgba[:, :, 3]).sum()), 'outside_previous_footprint_pixels': int(((rgba[:, :, 3] == 0) & (updated[:, :, 3] > 0)).sum()), 'white_never_decreased': True, 'partial_alpha_edge_byte_identical': bool(np.array_equal(updated[rgba[:, :, 3] < 255], rgba[rgba[:, :, 3] < 255])), 'outlined_outer_alpha_frozen': bool(cfg['outline']), 'native_padding_unchanged': True, 'subtransparent_cropped_fringe_max': fringe_max, 'horizontal_embolden': horizontal_stroke, 'vertical_extra': vertical_extra, 'directional_system_dash': directional_dash}
    return ((width, height, pixels), proof)
