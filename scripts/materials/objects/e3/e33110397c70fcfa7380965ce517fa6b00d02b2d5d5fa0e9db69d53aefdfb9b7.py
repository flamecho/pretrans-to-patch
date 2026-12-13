"""Proved Wind native TX4 subset; vector writer and independent scalar reader."""
import struct
import numpy as np
from PIL import Image, ImageDraw

def dimensions(blob):
    assert blob[:8] == b'xt.\x0000.1'
    assert struct.unpack_from('<H', blob, 8)[0] == 4
    width, height = struct.unpack_from('<HH', blob, 22)
    assert width % 32 == 0 and height % 8 == 0
    assert len(blob) >= 48 + width * height // 2 + 64
    return (width, height)

def palette(blob):
    width, height = dimensions(blob)
    begin = 48 + width * height // 2
    tail = blob[begin:]
    possibilities = []
    for offset in range(len(tail) - 63):
        values = np.frombuffer(tail[offset:offset + 64], dtype=np.uint8).reshape(16, 4)
        if np.all(values[:, :3] == 255) and values[0, 3] == 0 and (values[-1, 3] == 255) and np.all(np.diff(values[:, 3].astype(int)) > 0):
            possibilities.append(values.copy())
    assert len(possibilities) == 1
    return possibilities[0]

def decode(blob):
    width, height = dimensions(blob)
    raw = np.frombuffer(blob[48:48 + width * height // 2], dtype=np.uint8)
    rows = raw.reshape(height // 8, width // 32, 8, 16).transpose(0, 2, 1, 3).reshape(height, width // 2)
    pixels = np.empty((height, width), dtype=np.uint8)
    pixels[:, ::2], pixels[:, 1::2] = (rows & 15, rows >> 4)
    return pixels

def encode(original, pixels):
    width, height = dimensions(original)
    assert pixels.shape == (height, width) and np.max(pixels) <= 15
    rows = pixels[:, ::2] | pixels[:, 1::2] << 4
    raw = rows.reshape(height // 8, 8, width // 32, 16).transpose(0, 2, 1, 3).tobytes()
    return original[:48] + raw + original[48 + len(raw):]

def scalar_cell(blob, x, y, width, height=18):
    """Read a cell via explicit PSP block addresses, not the vector reshape."""
    texture_width, texture_height = dimensions(blob)
    assert 0 <= x < x + width <= texture_width and 0 <= y < y + height <= texture_height
    result = np.empty((height, width), dtype=np.uint8)
    row_bytes = texture_width // 2
    blocks_x = row_bytes // 16
    for row in range(height):
        for col in range(width):
            px, py = (x + col, y + row)
            byte_x = px // 2
            address = 48 + (py // 8 * blocks_x + byte_x // 16) * 128 + py % 8 * 16 + byte_x % 16
            value = blob[address]
            result[row, col] = value >> 4 * (px & 1) & 15
    return result

def render(font, char, width, alphas, baseline=15.5, height=18):
    factor, margin = (8, 4)
    image = Image.new('L', ((width + 2 * margin) * factor, (height + 2 * margin) * factor))
    natural_advance = font.getlength(char) / factor
    x = (width - natural_advance) / 2
    ImageDraw.Draw(image).text(((x + margin) * factor, (baseline + margin) * factor), char, font=font, anchor='ls', fill=255)
    down = np.asarray(image.resize((width + 2 * margin, height + 2 * margin), Image.Resampling.LANCZOS), dtype=int)
    quantized = np.argmin(np.abs(down[:, :, None] - np.asarray(alphas)[None, None, :]), axis=2).astype(np.uint8)
    interior = quantized[margin:margin + height, margin:margin + width].copy()
    quantized[margin:margin + height, margin:margin + width] = 0
    assert not np.any(quantized), f'Preview glyph clipping: {char}'
    return interior
