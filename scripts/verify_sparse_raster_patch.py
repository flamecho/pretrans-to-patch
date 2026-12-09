#!/usr/bin/env python3
"""Audit decoded raster edits confined to explicitly declared pixel rectangles.

This read-only helper accepts already decoded bytes, not a native font format.
Coordinates are integer pixels; boxes are [left, top, right, bottom), excluding
right/bottom. Supply the actual row stride and transparent pixel when relevant.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys


class AuditError(ValueError):
    pass


def verify_sparse_raster(before, after, width, height, bytes_per_pixel, boxes,
                         *, row_stride=None, blank_pixel=None):
    for label, value in (("width", width), ("height", height),
                         ("bytes_per_pixel", bytes_per_pixel)):
        if type(value) is not int or value <= 0:
            raise AuditError(f"{label} must be a positive integer")
    stride = width * bytes_per_pixel if row_stride is None else row_stride
    if type(stride) is not int or stride < width * bytes_per_pixel:
        raise AuditError("Row stride must fit the declared pixel width")
    if len(before) != stride * height or len(after) != stride * height:
        raise AuditError("Decoded length/dimensions/stride mismatch")
    if blank_pixel is not None and len(blank_pixel) != bytes_per_pixel:
        raise AuditError("Blank pixel size differs from bytes_per_pixel")
    boxes = [tuple(box) for box in boxes]
    by_row = {}
    for number, box in enumerate(boxes):
        if len(box) != 4 or any(type(value) is not int for value in box):
            raise AuditError("Each box needs four integer pixel coordinates")
        left, top, right, bottom = box
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise AuditError(f"Box outside raster: {box}")
        for y in range(top, bottom):
            by_row.setdefault(y, []).append((left, right, number))
    for spans in by_row.values():
        spans.sort()
        if any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
            raise AuditError("Allowed boxes overlap")
    changed_pixels = 0
    changed_per_box = [0] * len(boxes)
    for y in range(height):
        row_start = y * stride
        cursor = row_start
        for left, right, number in by_row.get(y, ()):
            begin = row_start + left * bytes_per_pixel
            end = row_start + right * bytes_per_pixel
            if before[cursor:begin] != after[cursor:begin]:
                raise AuditError(f"Pixels outside allowed boxes changed on row {y}")
            if blank_pixel is not None and before[begin:end] != blank_pixel * (right - left):
                raise AuditError(f"Previously occupied pixels in append box {number}")
            for at in range(begin, end, bytes_per_pixel):
                if before[at:at + bytes_per_pixel] != after[at:at + bytes_per_pixel]:
                    changed_pixels += 1
                    changed_per_box[number] += 1
            cursor = end
        # Padding bytes are outside every pixel box and must remain identical.
        if before[cursor:row_start + stride] != after[cursor:row_start + stride]:
            raise AuditError(f"Undeclared pixels or row padding changed on row {y}")
    return {
        "status": "PASS", "width": width, "height": height,
        "bytes_per_pixel": bytes_per_pixel, "row_stride": stride,
        "allowed_boxes": [list(box) for box in boxes],
        "changed_pixels": changed_pixels, "changed_pixels_per_box": changed_per_box,
        "all_other_pixels_and_row_padding_identical": True,
        "old_boxes_checked_against_explicit_blank_pixel": blank_pixel is not None,
        "before_sha256": hashlib.sha256(before).hexdigest(),
        "after_sha256": hashlib.sha256(after).hexdigest(),
    }


def parse_box(value):
    try:
        result = tuple(int(part) for part in value.split(","))
    except ValueError as error:
        raise argparse.ArgumentTypeError("Expected left,top,right,bottom") from error
    if len(result) != 4:
        raise argparse.ArgumentTypeError("Expected left,top,right,bottom")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--width", required=True, type=int)
    parser.add_argument("--height", required=True, type=int)
    parser.add_argument("--bytes-per-pixel", required=True, type=int)
    parser.add_argument("--row-stride", type=int)
    parser.add_argument("--allow-box", action="append", type=parse_box, default=[])
    parser.add_argument("--blank-pixel-hex", help="Exact original empty pixel bytes, e.g. ff for an indexed image")
    parser.add_argument("--output", type=Path, help="Optional new JSON report; never overwrites")
    args = parser.parse_args()
    try:
        blank = bytes.fromhex(args.blank_pixel_hex) if args.blank_pixel_hex is not None else None
        result = verify_sparse_raster(args.before.read_bytes(), args.after.read_bytes(),
                                      args.width, args.height, args.bytes_per_pixel,
                                      args.allow_box, row_stride=args.row_stride,
                                      blank_pixel=blank)
        text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as target:
                target.write(text)
        print(text, end="")
        return 0
    except (ValueError, OSError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
