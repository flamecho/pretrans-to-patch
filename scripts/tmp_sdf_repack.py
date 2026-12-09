"""Pack padded TextMeshPro SDF glyph cells into a single native-size alpha plane."""

from PIL import Image


def repack_sdf_atlas(atlas, glyphs, padding, size, *, ink_threshold=128):
    """Return a top-down L image and updated TMP glyph records, in input order.

    Supply a single atlas with intact SDF cells and the same padding that the
    renderer uses. Alpha values at or above ink_threshold define the ink. TMP
    rects are bottom-up. Width, height and bearings use one unit per texel.
    The function preserves advances, padded texels and glyph IDs. It does not
    write serialized objects or choose a texture format or stream location.
    """
    width, height = size
    if atlas.mode != "L" or min(width, height) <= 0 or padding <= 0 or not 1 <= ink_threshold <= 255:
        raise ValueError("expected an L-mode SDF, positive size and padding, and a valid ink threshold")

    threshold_table = [0] * ink_threshold + [255] * (256 - ink_threshold)
    cells = []
    for index, glyph in enumerate(glyphs):
        rect, metrics = glyph["m_GlyphRect"], glyph["m_Metrics"]
        x, y, w, h = (rect[field] for field in ("m_X", "m_Y", "m_Width", "m_Height"))
        top = atlas.height - y - h
        if (glyph["m_AtlasIndex"] != 0 or metrics["m_Width"] != w or metrics["m_Height"] != h
                or min(w, h) < 0 or x < padding or top < padding
                or x + w + padding > atlas.width or top + h + padding > atlas.height):
            raise ValueError(f"unsupported glyph metrics, page or padded source extent: {index}")
        bounds = atlas.crop((x, top, x + w, top + h)).point(threshold_table).getbbox() if w and h else None
        left, rise, right, bottom = bounds if bounds else (0, 0, w, h)
        cell_w, cell_h = right - left + 2 * padding, bottom - rise + 2 * padding
        cells.append((cell_h, cell_w, index, x + left - padding, top + rise - padding, left, rise))

    packed = Image.new("L", size)
    updated = list(glyphs)
    shelves = []
    next_y = 0
    for cell_h, cell_w, index, src_x, src_y, left, rise in sorted(cells, reverse=True):
        if cell_w > width:
            raise ValueError(f"glyph {index} is wider than the target atlas")
        fitting = [(width - shelf[1] - cell_w, i) for i, shelf in enumerate(shelves)
                   if shelf[1] + cell_w <= width]
        if fitting:
            _, shelf_id = min(fitting)
        else:
            if next_y + cell_h > height:
                raise ValueError(f"glyph {index} does not fit in the {width}x{height} atlas")
            shelf_id = len(shelves)
            shelves.append([next_y, 0])
            next_y += cell_h
        dst_y, dst_x = shelves[shelf_id]
        shelves[shelf_id][1] += cell_w
        packed.paste(atlas.crop((src_x, src_y, src_x + cell_w, src_y + cell_h)), (dst_x, dst_y))
        glyph = glyphs[index]
        metrics = glyph["m_Metrics"]
        w, h = cell_w - 2 * padding, cell_h - 2 * padding
        updated[index] = {
            **glyph,
            "m_Metrics": {
                **metrics, "m_Width": float(w), "m_Height": float(h),
                "m_HorizontalBearingX": metrics["m_HorizontalBearingX"] + left,
                "m_HorizontalBearingY": metrics["m_HorizontalBearingY"] - rise,
            },
            "m_GlyphRect": {"m_X": dst_x + padding, "m_Y": height - dst_y - cell_h + padding,
                             "m_Width": w, "m_Height": h},
        }
    return packed, updated
