"""Opt-in TMP/SDF symbol metric calculations; no Unity or game I/O.

The caller must establish the active atlas, alpha polarity/contour, top-down
orientation and intended symbol appearance. These functions do not select a
font, classify punctuation, change UV rectangles or validate runtime rendering.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from typing import Mapping


@dataclass(frozen=True)
class InkStats:
    rect_width: int
    rect_height: int
    centre_x_fraction: float
    centre_y_fraction: float
    ink_aspect: float
    ink_pixels: int


def f32(value: float) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("Metric must be finite")
    try:
        result = struct.unpack("<f", struct.pack("<f", value))[0]
    except (OverflowError, struct.error) as error:
        raise ValueError("Metric exceeds float32 range") from error
    if not math.isfinite(result):
        raise ValueError("Metric exceeds float32 range")
    return result


def measure_ink(alpha: bytes, width: int, height: int, *, threshold: int,
                high_is_ink: bool) -> InkStats:
    """Measure pixel-centre centroid and bbox at an explicit SDF contour.

    Input is one top-down, tightly packed 8-bit alpha/SDF glyph rectangle.
    A threshold comparison is strict; an exactly-on-contour pixel is excluded.
    Do not pass block-linear, bottom-up, RGB or premultiplied data directly.
    """
    if isinstance(width, bool) or isinstance(height, bool) or not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError("Positive integer rectangle dimensions are required")
    if not isinstance(alpha, bytes) or len(alpha) != width * height:
        raise ValueError("Expected tightly packed top-down alpha bytes")
    if isinstance(threshold, bool) or not isinstance(threshold, int) or not 0 <= threshold <= 255 or not isinstance(high_is_ink, bool):
        raise ValueError("Declare an 8-bit threshold and boolean polarity")
    count = sx = sy = 0
    xmin, ymin, xmax, ymax = width, height, -1, -1
    for index, value in enumerate(alpha):
        if not (value > threshold if high_is_ink else value < threshold):
            continue
        y, x = divmod(index, width)
        count += 1
        sx += x
        sy += y
        xmin, xmax = min(xmin, x), max(xmax, x)
        ymin, ymax = min(ymin, y), max(ymax, y)
    if not count:
        raise ValueError("The declared contour has no ink; do not calibrate whitespace")
    return InkStats(width, height, (sx / count + 0.5) / width,
                    (sy / count + 0.5) / height,
                    (xmax - xmin + 1) / (ymax - ymin + 1), count)


def _metrics(metrics: Mapping[str, float]) -> dict:
    result = dict(metrics)
    for field in ("m_Width", "m_Height", "m_HorizontalBearingX",
                  "m_HorizontalBearingY", "m_HorizontalAdvance"):
        if field not in result or not math.isfinite(float(result[field])):
            raise ValueError(f"Missing or nonfinite TMP metric: {field}")
    if result["m_Width"] <= 0 or result["m_Height"] <= 0 or result["m_HorizontalAdvance"] < 0:
        raise ValueError("Invalid drawable-glyph dimensions/advance")
    return result


def ink_position(metrics: Mapping[str, float], ink: InkStats) -> tuple[float, float]:
    """Ink centre relative to pen origin; y increases down from baseline."""
    m = _metrics(metrics)
    return (float(m["m_HorizontalBearingX"]) + ink.centre_x_fraction * float(m["m_Width"]),
            -float(m["m_HorizontalBearingY"]) + ink.centre_y_fraction * float(m["m_Height"]))


def align_symbol(metrics: Mapping[str, float], ink: InkStats, *,
                 target_y: float | None, centre_in_advance: bool) -> dict:
    """Change bearings only, for a specifically approved middle-dot/dash fix.

    target_y is measured from comparison glyphs in this same font face. Do not
    centre every character, comma or bracket by its individual ink bounds.
    Horizontal advance and unknown metric fields are retained verbatim.
    """
    m = _metrics(metrics)
    if not isinstance(centre_in_advance, bool):
        raise ValueError("Declare whether horizontal centring is intended")
    if centre_in_advance:
        m["m_HorizontalBearingX"] = f32(float(m["m_HorizontalAdvance"]) / 2 - ink.centre_x_fraction * float(m["m_Width"]))
    if target_y is not None:
        if not math.isfinite(float(target_y)):
            raise ValueError("Target centre must be finite")
        m["m_HorizontalBearingY"] = f32(ink.centre_y_fraction * float(m["m_Height"]) - float(target_y))
    return m


def round_symbol(metrics: Mapping[str, float], ink: InkStats) -> dict:
    """Opt-in correction for a proven distorted round mark.

    Preserve ink centre, height, advance and UV/atlas data. A naturally oval
    glyph must not be rounded merely because this calculation is available.
    The caller must check clipping and SDF shader/outline appearance separately.
    """
    m = _metrics(metrics)
    width = float(m["m_Height"]) * ink.rect_width / ink.rect_height / ink.ink_aspect
    m["m_Width"] = f32(width)
    # Use the rounded stored width so the preserved centre matches readback.
    m["m_HorizontalBearingX"] = f32(float(metrics["m_HorizontalBearingX"]) + ink.centre_x_fraction * (float(metrics["m_Width"]) - m["m_Width"]))
    return m
