#!/usr/bin/env python3
"""Read-only TTF/CFF cmap, outline, raster and optional approved-sample audit.

Needs fontTools and freetype-py. Inputs containing characters are plain UTF-8.
No game-resource parsing, font edits, native layout or runtime assertions.
"""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import sysconfig
import unicodedata

def configure_dependencies(location=None):
    """使用显式指定的外部缓存，不在技能中安装或自动搜寻本机路径。"""
    location = location or os.environ.get("PRETRANS_PYTHON_DEPS")
    if not location:
        return
    folder = Path(location).resolve()
    if not folder.is_dir():
        raise ValueError("指定的外部依赖目录不存在")
    wheel = f"cp{sys.version_info.major}{sys.version_info.minor}-{sysconfig.get_platform().replace('-', '_')}"
    children = [folder / wheel, folder / "py3-none-any"]
    selected = [p for p in children if p.is_dir()] or [folder]
    sys.path.extend(str(p) for p in selected)


def characters(text):
    return sorted({c for c in text if not c.isspace()
                   and unicodedata.category(c) not in {"Cc", "Cf", "Cs"}}, key=ord)


def raster(face, char, size):
    import freetype
    face.set_pixel_sizes(0, size)
    face.load_char(char, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING
                   | freetype.FT_LOAD_NO_AUTOHINT)
    g = face.glyph
    b = g.bitmap
    return (g.bitmap_left, g.bitmap_top, g.advance.x, g.advance.y,
            b.width, b.rows, b.pitch, bytes(b.buffer))


def signature(font, glyph_set, char):
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    name = font.getBestCmap()[ord(char)]
    pen = DecomposingRecordingPen(glyph_set)
    glyph_set[name].draw(pen)
    return pen.value, font["hmtx"][name]


def audit(font_path, text, sizes=(32,), compare=None, sample=None):
    import freetype
    from fontTools.ttLib import TTFont
    from fontTools.pens.boundsPen import BoundsPen

    required = characters(text)
    if not required:
        raise ValueError("Required text has no nonspace/noncontrol characters")
    sizes = sorted(set(sizes))
    if not sizes or any(type(n) is not int or n < 1 or n > 512 for n in sizes):
        raise ValueError("Pixel sizes must be integers from 1 through 512")
    if bool(compare) != (sample is not None):
        raise ValueError("--compare and --sample are required together")
    data = Path(font_path).read_bytes()
    font = TTFont(BytesIO(data))
    other = None
    try:
        cmap = font.getBestCmap() or {}
        gs = font.getGlyphSet()
        face = freetype.Face(BytesIO(data))
        missing, empty = [], []
        blank = {str(size): [] for size in sizes}
        for char in required:
            name = cmap.get(ord(char), ".notdef")
            if name == ".notdef" or not face.get_char_index(ord(char)):
                missing.append(char)
                continue
            pen = BoundsPen(gs)
            gs[name].draw(pen)
            if pen.bounds is None:
                empty.append(char)
            for size in sizes:
                if not any(raster(face, char, size)[-1]):
                    blank[str(size)].append(char)
        result = dict(status="PASS", font=str(Path(font_path).resolve()),
            bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
            format="CFF/CFF2" if "CFF " in font or "CFF2" in font else "TrueType/other outline",
            units_per_em=font["head"].unitsPerEm, cmap_entries=len(cmap), required_count=len(required),
            required_characters="".join(required), missing=missing, empty_outlines=empty,
            blank_rasters=blank, pixel_sizes=sizes,
            raster_flags="FT_LOAD_RENDER | FT_LOAD_NO_HINTING | FT_LOAD_NO_AUTOHINT",
            excluded="Unicode whitespace and Cc/Cf/Cs controls/formats/surrogates; private-use and unassigned codepoints are checked",
            scope="Supplied font/text only; no consumer selection, GPU, layout or game-runtime proof")
        if missing or empty or any(blank.values()):
            result["status"] = "FAIL"
        if compare:
            sample_chars = characters(sample)
            if not sample_chars:
                raise ValueError("Sample text has no nonspace/noncontrol characters")
            other_data = Path(compare).read_bytes()
            other = TTFont(BytesIO(other_data))
            other_cmap = other.getBestCmap() or {}
            other_gs = other.getGlyphSet()
            other_face = freetype.Face(BytesIO(other_data))
            absent, outlines, pixels = [], [], {str(size): [] for size in sizes}
            upem_equal = font["head"].unitsPerEm == other["head"].unitsPerEm
            for char in sample_chars:
                if (cmap.get(ord(char), ".notdef") == ".notdef"
                        or other_cmap.get(ord(char), ".notdef") == ".notdef"):
                    absent.append(char)
                    continue
                if not upem_equal or signature(font, gs, char) != signature(other, other_gs, char):
                    outlines.append(char)
                for size in sizes:
                    if raster(face, char, size) != raster(other_face, char, size):
                        pixels[str(size)].append(char)
            result["sample_comparison"] = dict(font=str(Path(compare).resolve()),
                sha256=hashlib.sha256(other_data).hexdigest(), sample_characters="".join(sample_chars),
                units_per_em_equal=upem_equal, missing_in_either_font=absent,
                outline_or_hmtx_mismatches=outlines, unhinted_raster_mismatches=pixels)
            if absent or outlines or any(pixels.values()):
                result["status"] = "FAIL"
        return result
    finally:
        font.close()
        if other is not None:
            other.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font")
    parser.add_argument("required", help="Plain UTF-8 required-character text")
    parser.add_argument("--size", type=int, action="append", help="Repeat for multiple pixel sizes; default32")
    parser.add_argument("--compare", help="Approved sample/full font")
    parser.add_argument("--sample", help="Plain UTF-8 sample-character text")
    parser.add_argument("--output", help="New UTF-8 JSON report; refuses overwrite")
    parser.add_argument("--dependency-root", help="Optional external Python cache; otherwise use the selected environment or PRETRANS_PYTHON_DEPS")
    args = parser.parse_args()
    try:
        configure_dependencies(args.dependency_root)
        if args.output and Path(args.output).exists():
            raise FileExistsError("Output already exists; choose a new report path")
        result = audit(args.font, Path(args.required).read_text("utf-8-sig"), args.size or [32],
            args.compare, Path(args.sample).read_text("utf-8-sig") if args.sample else None)
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with Path(args.output).open("x", encoding="utf8") as stream:
                stream.write(text)
        print(text, end="")
        return 0 if result["status"] == "PASS" else 1
    except Exception as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
