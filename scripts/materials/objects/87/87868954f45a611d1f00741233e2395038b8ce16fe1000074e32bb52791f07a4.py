"""Read/replace small BC4 glyph samples in this title's actual BFFNT container."""
from pathlib import Path
import struct
import sys
from PIL import Image
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'reference_sources'))
from bffnt_editor.core.parser import BFFNTParser
from bffnt_editor.texture.decoder import calculate_block_height, decode_bc4_block, get_addr_block_linear, parse_bntx

def encode_bc4(values):
    """Encode one 4x4 alpha block; caller retains bytes outside changed blocks."""
    low, high = (min(values), max(values))
    if low == high:
        return bytes([high, low]) + bytes(6)
    palette = [high, low] + [((7 - i) * high + i * low) // 7 for i in range(1, 7)]
    packed = 0
    for i, value in enumerate(values):
        index = min(range(8), key=lambda j: abs(palette[j] - value))
        packed |= index << 3 * i
    return bytes([high, low]) + packed.to_bytes(6, 'little')

class NativeFont:

    def __init__(self, data):
        self.data = data
        self.font = BFFNTParser().parse_bytes(data)
        self.tglp = self.font.tglp
        assert self.font.header.file_size == len(data)
        assert len(self.tglp.sheet_data) == 1
        self.texture, = parse_bntx(self.tglp.sheet_data[0])
        assert self.texture.format == 7425 and self.texture.num_mips == 1
        assert self.texture.array_count == self.tglp.sheet_count
        assert (self.texture.width, self.texture.height) == (self.tglp.sheet_width, self.tglp.sheet_height)
        self.block_height = calculate_block_height(self.texture.height // 4)
        self.bntx_data = self.tglp.sheet_data[0].index(b'BRTD') + 16
        self.data_start = self.tglp.sheet_data_offset + self.bntx_data
        assert data[self.data_start:self.data_start + len(self.texture.data)] == self.texture.data
        self.cache = {}

    def address(self, sheet, bx, by):
        offset = get_addr_block_linear(bx, by, self.texture.width // 4, 8, 0, self.block_height)
        assert offset + 8 <= self.texture.image_size
        return self.data_start + sheet * self.texture.image_size + offset

    def box(self, char):
        index = self.font.char_map[ord(char)]
        assert index >= 0
        sheet, row, column = self.font.get_glyph_position(index)
        return (index, sheet, column * (self.tglp.cell_width + 1) + 1, row * (self.tglp.cell_height + 1) + 1)

    def glyph(self, char):
        index, sheet, left, top = self.box(char)
        width, height = (self.tglp.cell_width, self.tglp.cell_height)
        out = bytearray(width * height)
        for y in range(height):
            raw_y = self.texture.height - 1 - (top + y)
            for x in range(width):
                raw_x = left + x
                key = (sheet, raw_x // 4, raw_y // 4)
                if key not in self.cache:
                    address = self.address(*key)
                    self.cache[key] = decode_bc4_block(self.data[address:address + 8])
                out[y * width + x] = self.cache[key][raw_y % 4 * 4 + raw_x % 4]
        return Image.frombytes('L', (width, height), bytes(out))

    def replace_samples(self, masks):
        output = bytearray(self.data)
        updates = {}
        for char, mask in masks.items():
            assert mask.size == (self.tglp.cell_width, self.tglp.cell_height)
            index, sheet, left, top = self.box(char)
            pixels = mask.load()
            for y in range(mask.height):
                raw_y = self.texture.height - 1 - (top + y)
                for x in range(mask.width):
                    raw_x = left + x
                    address = self.address(sheet, raw_x // 4, raw_y // 4)
                    if address not in updates:
                        updates[address] = bytearray(decode_bc4_block(self.data[address:address + 8]))
                    updates[address][raw_y % 4 * 4 + raw_x % 4] = pixels[x, y]
            bounds = mask.getbbox()
            assert bounds and bounds[2] < self.tglp.cell_width and (bounds[3] < self.tglp.cell_height)
            width_info = self.font.get_char_width(index)
            previous = self.font.finf.cwdh_offset - 8
            while previous:
                first, last, nxt = struct.unpack_from('<HHI', output, previous + 8)
                if first <= index <= last:
                    struct.pack_into('<bBB', output, previous + 16 + 3 * (index - first), width_info.left, bounds[2], width_info.char_width)
                    break
                previous = nxt - 8 if nxt else 0
            else:
                raise ValueError('Missing CWDH sample index')
        for address, values in updates.items():
            output[address:address + 8] = encode_bc4(values)
        assert len(output) == len(self.data)
        return bytes(output)
