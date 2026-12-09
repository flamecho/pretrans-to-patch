"""Read-only preview decoder for single-layer, block-linear Switch BNTX textures.

Supports BC1, BC3, BC4, BC5, BC7, and ASTC 12x12 (BNTX family 0x3A).
This script decodes a raw BNTX file to PNG. It does not encode, patch, resize,
or change the source texture or native archive.

Dependencies: numpy, Pillow, texture2ddecoder.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np
import texture2ddecoder
from PIL import Image


# BNTX format family -> (bytes per block, block width, block height).
BLOCK_INFO = {
    0x1A: (8, 4, 4),       # BC1
    0x1B: (16, 4, 4),      # BC2; recordable, but decoder is deliberately unsupported
    0x1C: (16, 4, 4),      # BC3
    0x1D: (8, 4, 4),       # BC4
    0x1E: (16, 4, 4),      # BC5
    0x20: (16, 4, 4),      # BC7
    0x3A: (16, 12, 12),    # ASTC 12x12
}


def texture_records(data: bytes) -> list[dict[str, int | str]]:
    """Read the BRTI fields needed to decode this constrained texture subset."""
    assert data[:8] == b"BNTX\0\0\0\0" and data[12:14] == b"\xff\xfe", "not a supported little-endian BNTX"
    assert struct.unpack_from("<I", data, 28)[0] == len(data), "BNTX size field mismatch"
    count = struct.unpack_from("<I", data, 36)[0]
    table = struct.unpack_from("<Q", data, 40)[0]
    rows = []
    for index in range(count):
        position = struct.unpack_from("<Q", data, table + index * 8)[0]
        assert data[position:position + 4] == b"BRTI", (index, "missing BRTI")
        name_pointer = struct.unpack_from("<Q", data, position + 96)[0]
        name_length = struct.unpack_from("<H", data, name_pointer)[0]
        name = data[name_pointer + 2:name_pointer + 2 + name_length].decode("utf-8")
        pointers = struct.unpack_from("<Q", data, position + 112)[0]
        row = {
            "index": index,
            "name": name,
            "tile": data[position + 16],
            "format": struct.unpack_from("<I", data, position + 28)[0],
            "width": struct.unpack_from("<I", data, position + 36)[0],
            "height": struct.unpack_from("<I", data, position + 40)[0],
            "depth": struct.unpack_from("<I", data, position + 44)[0],
            "arrays": struct.unpack_from("<I", data, position + 48)[0],
            "block_log2": struct.unpack_from("<I", data, position + 52)[0],
            "mips": struct.unpack_from("<H", data, position + 22)[0],
            "image_size": struct.unpack_from("<I", data, position + 80)[0],
            "component_selection": struct.unpack_from("<I", data, position + 88)[0],
            "pixel_offset": struct.unpack_from("<Q", data, pointers)[0],
        }
        assert row["tile"] == 1 and row["depth"] == row["arrays"] == row["mips"] == 1, (name, "requires one block-linear 2D surface")
        assert row["format"] >> 8 in BLOCK_INFO, (name, hex(row["format"] >> 8), "unsupported format family")
        assert row["pixel_offset"] + row["image_size"] <= len(data), (name, "image outside BNTX")
        assert 0 < row["width"] <= 16384 and 0 < row["height"] <= 16384, (name, "invalid dimensions")
        rows.append(row)
    assert len({row["name"] for row in rows}) == len(rows), "duplicate BNTX texture names"
    return rows


def block_addresses(row: dict[str, int | str]) -> np.ndarray:
    family = row["format"] >> 8
    block_size, block_width, block_height_pixels = BLOCK_INFO[family]
    width_blocks = (row["width"] + block_width - 1) // block_width
    height_blocks = (row["height"] + block_height_pixels - 1) // block_height_pixels
    y, x = np.mgrid[:height_blocks, :width_blocks]
    x_bytes = x.astype(np.int64) * block_size
    block_height_gobs = 1 << row["block_log2"]
    width_gobs = (width_blocks * block_size + 63) // 64
    offsets = (
        (y // (8 * block_height_gobs)) * 512 * block_height_gobs * width_gobs
        + (x_bytes // 64) * 512 * block_height_gobs
        + (y % (8 * block_height_gobs) // 8) * 512
        + (x_bytes % 64 // 32) * 256
        + (y % 8 // 2) * 64
        + (x_bytes % 32 // 16) * 32
        + (y % 2) * 16
        + x_bytes % 16
    )
    assert offsets.size and offsets.max() + block_size <= row["image_size"], (row["name"], "block address outside image")
    return offsets[..., None] + np.arange(block_size)


def linear_blocks(data: bytes, row: dict[str, int | str]) -> np.ndarray:
    start = row["pixel_offset"]
    surface = np.frombuffer(data[start:start + row["image_size"]], np.uint8)
    return surface[block_addresses(row)]


def decode(data: bytes, row: dict[str, int | str], flip_y: bool = False) -> Image.Image:
    family = row["format"] >> 8
    encoded = linear_blocks(data, row).tobytes()
    if family == 0x3A:
        # This BNTX family is specifically ASTC 12x12. Do not infer its
        # footprint from the fact that ASTC blocks are always 16 bytes.
        raw = texture2ddecoder.decode_astc(encoded, row["width"], row["height"], 12, 12)
    else:
        decoders = {
            0x1A: texture2ddecoder.decode_bc1,
            0x1C: texture2ddecoder.decode_bc3,
            0x1D: texture2ddecoder.decode_bc4,
            0x1E: texture2ddecoder.decode_bc5,
            0x20: texture2ddecoder.decode_bc7,
        }
        assert family in decoders, (row["name"], "BC2 decoder not validated")
        raw = decoders[family](encoded, row["width"], row["height"])
    bgra = np.frombuffer(raw, np.uint8).reshape(row["height"], row["width"], 4)
    rgba = bgra[:, :, [2, 1, 0, 3]]
    channels = [
        np.zeros(rgba.shape[:2], np.uint8),
        np.full(rgba.shape[:2], 255, np.uint8),
        rgba[:, :, 0], rgba[:, :, 1], rgba[:, :, 2], rgba[:, :, 3],
    ]
    selectors = [(row["component_selection"] >> (i * 8)) & 255 for i in range(4)]
    assert all(selector < len(channels) for selector in selectors), (row["name"], selectors)
    output = np.stack([channels[selector] for selector in selectors], axis=2)
    if flip_y:
        output = output[::-1].copy()
    return Image.fromarray(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bntx", type=Path, help="raw, extracted BNTX file")
    parser.add_argument("output", type=Path, help="PNG output path; must not already exist")
    parser.add_argument("--index", type=int, default=0, help="texture table index (default: 0)")
    parser.add_argument("--flip-y", action="store_true", help="flip vertically only when source evidence requires it")
    args = parser.parse_args()
    assert args.bntx.is_file(), args.bntx
    assert not args.output.exists(), f"refusing to overwrite: {args.output}"
    data = args.bntx.read_bytes()
    rows = texture_records(data)
    assert 0 <= args.index < len(rows), (args.index, len(rows))
    row = rows[args.index]
    image = decode(data, row, args.flip_y)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.output)
    print(json.dumps({
        "input_sha256": hashlib.sha256(data).hexdigest(),
        "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "texture": row["name"],
        "format_family": f"0x{row['format'] >> 8:02X}",
        "dimensions": [image.width, image.height],
        "output": str(args.output),
        "source_modified": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
