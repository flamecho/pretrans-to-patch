"""
Texture Encoder - Encodes images back to BFFNT-compatible formats.

For Nintendo Switch (NX) platform, this produces BC4-compressed BNTX textures
with proper block-linear swizzling.
"""
import struct
from dataclasses import dataclass
from typing import List, Tuple
from PIL import Image
from .decoder import div_round_up, round_up, pow2_round_up, calculate_block_height, get_addr_block_linear, get_format_info

def encode_bc4_block(pixels: bytes) -> bytes:
    """
    Encode a 4x4 block of alpha values to BC4 format.
    
    BC4 stores 16 alpha values using 2 endpoint values + 48-bit indices.
    We use optimal encoding to minimize quality loss.
    
    Args:
        pixels: 16 bytes, one alpha value per pixel in row-major order
        
    Returns:
        8 bytes of BC4 encoded data
    """
    if len(pixels) < 16:
        pixels = pixels + bytes(16 - len(pixels))
    min_alpha = min(pixels)
    max_alpha = max(pixels)
    if min_alpha == max_alpha:
        alpha0 = min_alpha
        alpha1 = min_alpha
        indices = 0
    else:
        alpha0 = max_alpha
        alpha1 = min_alpha
        alphas = [0] * 8
        alphas[0] = alpha0
        alphas[1] = alpha1
        alphas[2] = (6 * alpha0 + 1 * alpha1) // 7
        alphas[3] = (5 * alpha0 + 2 * alpha1) // 7
        alphas[4] = (4 * alpha0 + 3 * alpha1) // 7
        alphas[5] = (3 * alpha0 + 4 * alpha1) // 7
        alphas[6] = (2 * alpha0 + 5 * alpha1) // 7
        alphas[7] = (1 * alpha0 + 6 * alpha1) // 7
        indices = 0
        for i in range(16):
            pixel_value = pixels[i]
            best_idx = 0
            best_diff = abs(alphas[0] - pixel_value)
            for j in range(1, 8):
                diff = abs(alphas[j] - pixel_value)
                if diff < best_diff:
                    best_diff = diff
                    best_idx = j
            indices |= best_idx << i * 3
    result = bytearray(8)
    result[0] = alpha0
    result[1] = alpha1
    result[2:8] = indices.to_bytes(6, 'little')
    return bytes(result)

def encode_rgba_to_bc4(image: Image.Image) -> bytes:
    """
    Encode an RGBA image to BC4 format using the alpha channel.
    
    Args:
        image: PIL Image in RGBA format
        
    Returns:
        BC4 encoded bytes
    """
    width, height = image.size
    if image.mode == 'RGBA':
        alpha = image.split()[3]
    elif image.mode == 'LA':
        alpha = image.split()[1]
    elif image.mode == 'L':
        alpha = image
    else:
        alpha = image.convert('RGBA').split()[3]
    alpha_data = alpha.tobytes()
    block_width = div_round_up(width, 4)
    block_height = div_round_up(height, 4)
    result = bytearray(block_width * block_height * 8)
    for by in range(block_height):
        for bx in range(block_width):
            block_pixels = bytearray(16)
            for py in range(4):
                for px in range(4):
                    x = bx * 4 + px
                    y = by * 4 + py
                    if x < width and y < height:
                        idx = y * width + x
                        block_pixels[py * 4 + px] = alpha_data[idx]
                    else:
                        block_pixels[py * 4 + px] = 0
            encoded = encode_bc4_block(bytes(block_pixels))
            block_idx = by * block_width + bx
            out_offset = block_idx * 8
            result[out_offset:out_offset + 8] = encoded
    return bytes(result)

def swizzle_block_linear(width: int, height: int, blk_width: int, blk_height: int, bpp: int, data: bytes) -> bytes:
    """
    Swizzle linear data to block-linear tiled format.
    
    This is the reverse of deswizzle_block_linear.
    
    Args:
        width: Texture width in pixels
        height: Texture height in pixels  
        blk_width: Block width (1 for uncompressed, 4 for BCn)
        blk_height: Block height (1 for uncompressed, 4 for BCn)
        bpp: Bytes per pixel/block
        data: Linear texture data
        
    Returns:
        Swizzled data suitable for Switch GPU
    """
    width_in_blocks = div_round_up(width, blk_width)
    height_in_blocks = div_round_up(height, blk_height)
    gob_block_height = calculate_block_height(height_in_blocks)
    image_width_in_gobs = div_round_up(width_in_blocks * bpp, 64)
    height_in_gob_blocks = div_round_up(height_in_blocks, 8 * gob_block_height)
    swizzled_size = image_width_in_gobs * height_in_gob_blocks * 512 * gob_block_height
    linear_size = width_in_blocks * height_in_blocks * bpp
    swizzled_size = max(swizzled_size, linear_size)
    result = bytearray(swizzled_size)
    for y in range(height_in_blocks):
        for x in range(width_in_blocks):
            pos_linear = (y * width_in_blocks + x) * bpp
            pos = get_addr_block_linear(x, y, width_in_blocks, bpp, 0, gob_block_height)
            if pos_linear + bpp <= len(data) and pos + bpp <= swizzled_size:
                result[pos:pos + bpp] = data[pos_linear:pos_linear + bpp]
    return bytes(result)

@dataclass
class BNTXBuildParams:
    """Parameters for building a BNTX file."""
    name: str = 'font_texture'
    width: int = 1024
    height: int = 1024
    format_code: int = 7425
    array_count: int = 1
    alignment: int = 512

def build_bntx(sheets: List[Image.Image], params: BNTXBuildParams=None) -> bytes:
    """
    Build a BNTX file from a list of texture sheets.
    
    Args:
        sheets: List of PIL Images (will use alpha channel for BC4)
        params: Build parameters
        
    Returns:
        Complete BNTX file bytes
    """
    if params is None:
        params = BNTXBuildParams()
    if not sheets:
        raise ValueError('No sheets provided')
    width, height = sheets[0].size
    params.width = width
    params.height = height
    params.array_count = len(sheets)
    bpp, blk_width, blk_height = get_format_info(params.format_code)
    encoded_sheets = []
    for sheet in sheets:
        flipped = sheet.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        if params.format_code in (513,):
            linear_data = bytes(flipped.convert('RGBA').split()[3].tobytes())
        else:
            linear_data = encode_rgba_to_bc4(flipped)
        swizzled = swizzle_block_linear(width, height, blk_width, blk_height, bpp, linear_data)
        encoded_sheets.append(swizzled)
    sheet_size = len(encoded_sheets[0]) if encoded_sheets else 0
    total_texture_size = sheet_size * len(encoded_sheets)
    bntx_header_size = 32
    nx_header_size = 40
    brti_size = 256
    str_table_size = 32
    brtd_header_size = 16
    data_offset = 4096
    file_size = data_offset + total_texture_size
    result = bytearray(file_size)
    result[0:4] = b'BNTX'
    result[4:8] = struct.pack('<I', 32)
    result[8:12] = struct.pack('<I', file_size)
    result[12:14] = struct.pack('>H', 65534)
    result[14:16] = struct.pack('<H', 64)
    result[16:20] = struct.pack('<I', len(params.name) + 2)
    result[20:22] = struct.pack('<H', 0)
    result[22:24] = struct.pack('<H', 0)
    result[24:28] = struct.pack('<I', file_size)
    result[32:36] = b'NX  '
    result[36:40] = struct.pack('<I', 1)
    result[40:48] = struct.pack('<q', 56)
    result[48:56] = struct.pack('<q', 72)
    result[56:64] = struct.pack('<q', 96)
    result[64:72] = struct.pack('<q', 512 - 64)
    brti_offset = 96
    result[brti_offset:brti_offset + 4] = b'BRTI'
    result[brti_offset + 4:brti_offset + 8] = struct.pack('<I', brti_size)
    result[brti_offset + 8:brti_offset + 12] = struct.pack('<I', brti_size)
    result[brti_offset + 16] = 1
    result[brti_offset + 17] = 2
    result[brti_offset + 18:brti_offset + 20] = struct.pack('<H', 0)
    result[brti_offset + 20:brti_offset + 22] = struct.pack('<H', 0)
    result[brti_offset + 22:brti_offset + 24] = struct.pack('<H', 1)
    result[brti_offset + 24:brti_offset + 28] = struct.pack('<I', 1)
    result[brti_offset + 28:brti_offset + 32] = struct.pack('<I', params.format_code)
    result[brti_offset + 32:brti_offset + 36] = struct.pack('<I', 1)
    result[brti_offset + 36:brti_offset + 40] = struct.pack('<I', width)
    result[brti_offset + 40:brti_offset + 44] = struct.pack('<I', height)
    result[brti_offset + 44:brti_offset + 48] = struct.pack('<I', 1)
    result[brti_offset + 48:brti_offset + 52] = struct.pack('<I', params.array_count)
    block_height_log2 = 0
    height_in_blocks = div_round_up(height, blk_height)
    gob_block_height = calculate_block_height(height_in_blocks)
    while 1 << block_height_log2 < gob_block_height and block_height_log2 < 4:
        block_height_log2 += 1
    result[brti_offset + 56:brti_offset + 60] = struct.pack('<I', block_height_log2)
    result[brti_offset + 80:brti_offset + 84] = struct.pack('<I', sheet_size)
    result[brti_offset + 84:brti_offset + 88] = struct.pack('<I', params.alignment)
    name_offset = 512
    result[brti_offset + 96:brti_offset + 104] = struct.pack('<q', name_offset)
    name_bytes = params.name.encode('utf-8')
    result[name_offset:name_offset + 2] = struct.pack('<H', len(name_bytes))
    result[name_offset + 2:name_offset + 2 + len(name_bytes)] = name_bytes
    brtd_offset = data_offset - brtd_header_size
    result[brtd_offset:brtd_offset + 4] = b'BRTD'
    result[brtd_offset + 4:brtd_offset + 8] = struct.pack('<I', total_texture_size + brtd_header_size)
    offset = data_offset
    for sheet_data in encoded_sheets:
        result[offset:offset + len(sheet_data)] = sheet_data
        offset += sheet_size
    return bytes(result)

def encode_sheets_for_bffnt(sheets: List[Image.Image], texture_format: int=7425) -> Tuple[bytes, int]:
    """
    Encode sheet images for embedding in BFFNT.
    
    Args:
        sheets: List of PIL Images
        texture_format: BNTX format code (default BC4 UNORM)
        
    Returns:
        Tuple of (BNTX bytes, sheet size)
    """
    params = BNTXBuildParams(format_code=texture_format)
    bntx_data = build_bntx(sheets, params)
    if sheets:
        bpp, blk_width, blk_height = get_format_info(texture_format)
        width, height = sheets[0].size
        width_in_blocks = div_round_up(width, blk_width)
        height_in_blocks = div_round_up(height, blk_height)
        sheet_size = width_in_blocks * height_in_blocks * bpp
    else:
        sheet_size = 0
    return (bntx_data, sheet_size)
