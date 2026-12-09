"""Read-only geometry for adapter-supplied legacy bitmap font records.

Contract: glyph.advance and glyph.vert{x,y,width,height}, baseline at (0,0),
positive y upward; signed quad dimensions allowed. Caller proves this contract,
expands macros in a temporary view, and supplies scale/pitch/native frame limits.
This module does not decode atlas pixels, segment text, wrap, or choose a font.
"""
import math


def _number(value):
    if not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError("Metrics must be finite numbers")
    return float(value)


def measure_line(text, glyphs, *, scale):
    scale = _number(scale)
    if scale <= 0:
        raise ValueError("Scale must be positive")
    pen, boxes = 0.0, []
    for character in text:
        if character in "\r\n":
            raise ValueError("Pass exactly one prepared visual line")
        if ord(character) not in glyphs:
            raise ValueError(f"Missing native mapping: U+{ord(character):04X}")
        glyph = glyphs[ord(character)]
        advance = _number(glyph["advance"])
        if advance < 0:
            raise ValueError("Negative advances require a different adapter")
        vert = glyph["vert"]
        x, y, width, height = [_number(vert[k]) for k in ("x", "y", "width", "height")]
        if width and height:
            boxes.append((pen + min(x, x + width), max(y, y + height),
                          pen + max(x, x + width), min(y, y + height)))
        pen += advance
    box = None if not boxes else [min(b[0] for b in boxes) * scale,
                                  max(b[1] for b in boxes) * scale,
                                  max(b[2] for b in boxes) * scale,
                                  min(b[3] for b in boxes) * scale]
    return {"advance_width": pen * scale, "ink_box_y_up": box,
            "right_extent_from_pen_origin": max(pen * scale, box[2] if box else 0.0),
            "left_overhang": min(0.0, box[0] if box else 0.0)}


def measure_rows(lines, glyphs, *, scale, line_pitch):
    pitch = _number(line_pitch)
    if pitch <= 0:
        raise ValueError("Line pitch must be positive")
    rows = [measure_line(line, glyphs, scale=scale) for line in lines]
    boxes = [(i, row["ink_box_y_up"]) for i, row in enumerate(rows) if row["ink_box_y_up"]]
    # Convert y-up quads into top-down row positions with unmodified baseline pitch.
    top = min((i * pitch - b[1] for i, b in boxes), default=0.0)
    bottom = max((i * pitch - b[3] for i, b in boxes), default=0.0)
    return {"rows": rows, "max_right_extent": max((r["right_extent_from_pen_origin"] for r in rows), default=0.0),
            "min_left_overhang": min((r["left_overhang"] for r in rows), default=0.0),
            "top": top, "bottom": bottom, "ink_height_span": bottom - top}
