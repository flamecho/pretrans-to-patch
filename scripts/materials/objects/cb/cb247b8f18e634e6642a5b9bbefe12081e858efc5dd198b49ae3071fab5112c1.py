"""Place WenKai on a shared baseline within the native fixed-size glyph cells."""
from functools import lru_cache
import math
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

@lru_cache(maxsize=8)
def typography(path, size):
    with TTFont(path) as font:
        upem = font['head'].unitsPerEm
        ascender = font['OS/2'].sTypoAscender
        descender = font['OS/2'].sTypoDescender
    return {'units_per_em': upem, 'typo_ascender': ascender, 'typo_descender': descender, 'face_size': size, 'baseline': math.ceil(size * ascender / upem)}

def single_byte_character(char):
    try:
        return len(char.encode('cp932')) == 1
    except UnicodeError:
        return False

def baseline_glyph(font, char, cell=60, sample_width=None, details=False):
    """Preserve glyph bearings; native ASCII glyphs use the left half-cell."""
    metric = typography(str(font.path), font.size)
    baseline = metric['baseline']
    if sample_width is None:
        sample_width = cell // 2 if cell == 60 and single_byte_character(char) else cell
    assert 0 < sample_width <= cell and 0 < baseline < cell
    advance = float(font.getlength(char))
    guard = 32
    canvas = Image.new('L', (max(128, math.ceil(advance) + guard * 2), cell + guard * 2))
    ImageDraw.Draw(canvas).text((guard, guard + baseline), char, font=font, fill=255, anchor='ls')
    ink = canvas.getbbox()
    tile = Image.new('L', (cell, cell))
    info = {**metric, 'cell_size': cell, 'sample_width': sample_width, 'character': char, 'advance': advance, 'horizontal_scale': 1.0, 'bearing_origin_y': baseline, 'edge_rows_folded': 0}
    if ink:
        x0, y0, x1, y1 = (ink[0] - guard, ink[1] - guard, ink[2] - guard, ink[3] - guard)
        assert y0 >= 0, (char, 'glyph ascender exceeds the native cell', y0)
        left, right = (min(0, x0), max(math.ceil(advance), x1))
        logical_width = max(1, right - left)
        target_width = min(sample_width, logical_width)
        horizontal_scale = target_width / logical_width
        margin = (sample_width - target_width) // 2
        strip = canvas.crop((guard + left, guard, guard + right, guard + cell))
        if target_width != logical_width:
            strip = strip.resize((target_width, cell), Image.Resampling.LANCZOS)
        tile.paste(strip, (margin, 0))
        if y1 > cell:
            assert y1 - cell == 1 and char == 'β', (char, y1, cell)
            edge = canvas.crop((guard + left, guard + cell, guard + right, guard + y1))
            if target_width != logical_width:
                edge = edge.resize((target_width, 1), Image.Resampling.LANCZOS)
            last = tile.crop((margin, cell - 1, margin + target_width, cell))
            merged = bytes((max(a, b) for a, b in zip(last.tobytes(), edge.tobytes())))
            tile.paste(Image.frombytes('L', (target_width, 1), merged), (margin, cell - 1))
            info['edge_rows_folded'] = 1
        info.update(horizontal_scale=horizontal_scale, origin_x=margin - left * horizontal_scale, reference_ink=[x0, y0, x1, y1], ink_box=tile.getbbox())
        assert tile.getbbox() and tile.getbbox()[2] <= sample_width
    else:
        assert char.isspace(), char
        info.update(origin_x=0, reference_ink=None, ink_box=None)
    return (tile, info) if details else tile

def legacy_centered_glyph(font, char, cell=60):
    """Reproduce historical bytes only when verifying a superseded package."""
    tile = Image.new('L', (cell, cell))
    draw = ImageDraw.Draw(tile)
    bounds = draw.textbbox((0, 0), char, font=font)
    x = (cell - bounds[2] + bounds[0]) // 2 - bounds[0]
    y = (cell - bounds[3] + bounds[1]) // 2 - bounds[1]
    draw.text((x, y), char, font=font, fill=255)
    return tile
