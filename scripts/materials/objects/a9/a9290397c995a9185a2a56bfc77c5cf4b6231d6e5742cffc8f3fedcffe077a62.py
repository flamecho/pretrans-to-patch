"""Scoped BNTX block-linear BCn texture reader; no changes to native metadata."""
import struct
import numpy as np
import texture2ddecoder
from PIL import Image
BLOCK_INFO = {26: (8, 4, 4), 27: (16, 4, 4), 28: (16, 4, 4), 29: (8, 4, 4), 30: (16, 4, 4), 32: (16, 4, 4), 58: (16, 12, 12)}

def texture_records(data):
    assert data[:8] == b'BNTX\x00\x00\x00\x00' and data[12:14] == b'\xff\xfe'
    assert struct.unpack_from('<I', data, 28)[0] == len(data)
    count = struct.unpack_from('<I', data, 36)[0]
    table = struct.unpack_from('<Q', data, 40)[0]
    result = []
    for index in range(count):
        position = struct.unpack_from('<Q', data, table + index * 8)[0]
        assert data[position:position + 4] == b'BRTI'
        name_pointer = struct.unpack_from('<Q', data, position + 96)[0]
        length = struct.unpack_from('<H', data, name_pointer)[0]
        name = data[name_pointer + 2:name_pointer + 2 + length].decode('utf-8')
        pointers = struct.unpack_from('<Q', data, position + 112)[0]
        row = {'index': index, 'name': name, 'brti': position, 'tile': data[position + 16], 'format': struct.unpack_from('<I', data, position + 28)[0], 'width': struct.unpack_from('<I', data, position + 36)[0], 'height': struct.unpack_from('<I', data, position + 40)[0], 'depth': struct.unpack_from('<I', data, position + 44)[0], 'arrays': struct.unpack_from('<I', data, position + 48)[0], 'block_log2': struct.unpack_from('<I', data, position + 52)[0], 'mips': struct.unpack_from('<H', data, position + 22)[0], 'image_size': struct.unpack_from('<I', data, position + 80)[0], 'component_selection': struct.unpack_from('<I', data, position + 88)[0], 'pixel_offset': struct.unpack_from('<Q', data, pointers)[0]}
        assert row['tile'] == 1 and row['depth'] == row['arrays'] == row['mips'] == 1, row
        assert row['format'] >> 8 in BLOCK_INFO
        assert row['pixel_offset'] + row['image_size'] <= len(data)
        result.append(row)
    assert len({row['name'] for row in result}) == len(result)
    return result

def block_addresses(row):
    block_size, block_width, block_height_pixels = BLOCK_INFO[row['format'] >> 8]
    width = (row['width'] + block_width - 1) // block_width
    height = (row['height'] + block_height_pixels - 1) // block_height_pixels
    y, x = np.mgrid[:height, :width]
    x_bytes = x.astype(np.int64) * block_size
    block_height = 1 << row['block_log2']
    width_gobs = (width * block_size + 63) // 64
    offsets = y // (8 * block_height) * 512 * block_height * width_gobs + x_bytes // 64 * 512 * block_height + y % (8 * block_height) // 8 * 512 + x_bytes % 64 // 32 * 256 + y % 8 // 2 * 64 + x_bytes % 32 // 16 * 32 + y % 2 * 16 + x_bytes % 16
    assert offsets.max() + block_size <= row['image_size']
    return offsets[..., None] + np.arange(block_size)

def linear_blocks(data, row):
    start = row['pixel_offset']
    pixels = np.frombuffer(data[start:start + row['image_size']], np.uint8)
    return pixels[block_addresses(row)]

def decode(data, row, flip=False):
    family = row['format'] >> 8
    if family == 58:
        raw = texture2ddecoder.decode_astc(linear_blocks(data, row).tobytes(), row['width'], row['height'], 12, 12)
    else:
        decoder = {26: texture2ddecoder.decode_bc1, 27: texture2ddecoder.decode_bc3, 28: texture2ddecoder.decode_bc3, 29: texture2ddecoder.decode_bc4, 30: texture2ddecoder.decode_bc5, 32: texture2ddecoder.decode_bc7}[family]
        assert family != 27, 'BC2 requires an explicitly validated decoder'
        raw = decoder(linear_blocks(data, row).tobytes(), row['width'], row['height'])
    bgra = np.frombuffer(raw, np.uint8).reshape(row['height'], row['width'], 4)
    rgba = bgra[:, :, [2, 1, 0, 3]]
    channels = [np.zeros(rgba.shape[:2], np.uint8), np.full(rgba.shape[:2], 255, np.uint8)]
    channels += [rgba[:, :, index] for index in range(4)]
    selectors = [row['component_selection'] >> index * 8 & 255 for index in range(4)]
    assert all((index < 6 for index in selectors))
    output = np.stack([channels[index] for index in selectors], axis=2)
    return Image.fromarray(output[::-1].copy() if flip else output)

def replace_blocks(data, row, blocks, changed_blocks):
    expected = linear_blocks(data, row)
    assert blocks.shape == expected.shape and changed_blocks.shape == expected.shape[:2]
    addresses = block_addresses(row)
    output = bytearray(data)
    target = np.frombuffer(output, np.uint8)
    indices = row['pixel_offset'] + addresses[changed_blocks]
    target[indices] = blocks[changed_blocks]
    assert np.array_equal(linear_blocks(output, row)[~changed_blocks], expected[~changed_blocks])
    return bytes(output)
