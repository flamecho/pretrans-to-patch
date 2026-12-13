"""Read the PSP PGF subset needed for native glyph previews (read-only)."""
from pathlib import Path
import struct
from PIL import Image
HEADER = 392
CHAR_GLYPH = 32
METRIC_DIM = 4
METRIC_X = 8
METRIC_Y = 16
METRIC_ADV = 32
BMP_H_ROWS = 1
BMP_V_ROWS = 2

def bits(data, pos, n):
    if n == 0:
        return 0
    if n < 0 or n > 32 or pos < 0 or (pos + n > len(data) * 8):
        raise ValueError(('bit range', pos, n, len(data)))
    wordpos, bitoff = divmod(pos, 32)
    need = bitoff + n
    count = (need + 31) // 32
    word = int.from_bytes(data[wordpos * 4:(wordpos + count) * 4], 'little')
    return word >> bitoff & (1 << n) - 1

def s32bits(data, pos):
    value = bits(data, pos, 32)
    return value - (1 << 32) if value & 2147483648 else value

class PGF:

    def __init__(self, path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        if len(self.data) < HEADER or self.data[4:8] not in (b'PGF0', b'PGF\x00'):
            raise ValueError(f'not a PGF: {self.path}')
        u16 = lambda off: struct.unpack_from('<H', self.data, off)[0]
        s32 = lambda off: struct.unpack_from('<i', self.data, off)[0]
        self.revision = s32(8)
        self.version = s32(12)
        self.map_len, self.ptr_len = struct.unpack_from('<II', self.data, 16)
        self.map_bpe, self.ptr_bpe = struct.unpack_from('<II', self.data, 24)
        self.bpp = self.data[34]
        if self.bpp != 4 or not (0 < self.map_bpe <= 32 and 0 < self.ptr_bpe <= 32):
            raise ValueError('Unsupported PGF bit depth/table width')
        if not (0 < self.map_len <= 65536 and 0 < self.ptr_len <= 65536):
            raise ValueError('Unsupported PGF table count')
        self.h_size, self.v_size, self.h_res, self.v_res = struct.unpack_from('<iiii', self.data, 36)
        self.font_name = self.data[53:117].split(b'\x00', 1)[0].decode('ascii', 'replace')
        self.font_type = self.data[117:181].split(b'\x00', 1)[0].decode('ascii', 'replace')
        self.first, self.last = (u16(182), u16(184))
        if self.first > self.last:
            raise ValueError('Invalid PGF character range')
        self.max_asc, self.max_desc, self.max_left, self.max_base, self.min_center, self.max_top = struct.unpack_from('<iiiiii', self.data, 212)
        self.max_adv = struct.unpack_from('<ii', self.data, 236)
        self.max_size = struct.unpack_from('<ii', self.data, 244)
        self.max_w, self.max_h = struct.unpack_from('<HH', self.data, 252)
        self.dim_len, self.x_len, self.y_len, self.adv_len = self.data[258:262]
        self.shadow_len, self.shadow_bpe = struct.unpack_from('<ii', self.data, 364)
        self.rev3 = struct.unpack_from('<iiiii', self.data, HEADER) if self.revision == 3 else (0, 0, 0, 0, 0)
        if self.revision not in (2, 3):
            raise ValueError(f'unsupported PGF revision {self.revision}')
        if min(self.map_len, self.ptr_len, self.map_bpe, self.ptr_bpe, self.shadow_len, self.shadow_bpe) < 0:
            raise ValueError('negative PGF table size')
        if self.shadow_bpe > 32:
            raise ValueError('Unsupported PGF shadow table width')
        off = HEADER + (20 if self.revision == 3 else 0)
        self.dimension = self._read_metric_table(off, self.dim_len)
        off += self.dim_len * 8
        self.x_adjust = self._read_metric_table(off, self.x_len)
        off += self.x_len * 8
        self.y_adjust = self._read_metric_table(off, self.y_len)
        off += self.y_len * 8
        self.advance = self._read_metric_table(off, self.adv_len)
        off += self.adv_len * 8
        shadow_bytes = (self.shadow_len * self.shadow_bpe + 31) // 32 * 4
        self.shadow_map = self.data[off:off + shadow_bytes]
        off += shadow_bytes
        comp1_len, comp2_len = (self.rev3[1], self.rev3[3])
        if self.revision == 3:
            comp1_len &= 65535
            comp2_len &= 65535
            if comp1_len or comp2_len:
                raise ValueError('Revision 3 compressed character ranges are not implemented by this title preview reader')
        if self.revision == 3:
            self.compression1 = struct.unpack_from('<' + 'H' * (comp1_len * 2), self.data, off) if comp1_len else ()
            off += comp1_len * 4
            self.compression2 = struct.unpack_from('<' + 'H' * (comp2_len * 2), self.data, off) if comp2_len else ()
            off += comp2_len * 4
        else:
            self.compression1 = self.compression2 = ()
        map_bytes = (self.map_len * self.map_bpe + 31) // 32 * 4
        self.map_data = self.data[off:off + map_bytes]
        off += map_bytes
        ptr_bytes = (self.ptr_len * self.ptr_bpe + 31) // 32 * 4
        self.ptr_data = self.data[off:off + ptr_bytes]
        off += ptr_bytes
        self.font_data = self.data[off:]
        self.font_data_offset = off
        self.ptr_table_offset = off - ptr_bytes
        if len(self.map_data) != map_bytes or len(self.ptr_data) != ptr_bytes or (not self.font_data):
            raise ValueError('PGF tables exceed file bounds')
        self.char_map = [bits(self.map_data, i * self.map_bpe, self.map_bpe) for i in range(self.map_len)]
        self.char_ptrs = []
        for i in range(self.ptr_len):
            value = bits(self.ptr_data, i * self.ptr_bpe, self.ptr_bpe)
            self.char_ptrs.append(value)
        self.glyphs = [self._glyph(pointer * 32) if pointer >= 0 else None for pointer in self.char_ptrs]

    def _read_metric_table(self, off, length):
        if off + length * 8 > len(self.data):
            raise ValueError('PGF metric table out of bounds')
        rows = [struct.unpack_from('<ii', self.data, off + index * 8) for index in range(length)]
        return ([row[0] for row in rows], [row[1] for row in rows])

    @staticmethod
    def _metric(table, index, name):
        if index >= len(table[0]) or index >= len(table[1]):
            raise ValueError(f'PGF {name} metric index outside table: {index}')
        return table[0][index], table[1][index]

    def _glyph(self, pos):
        if pos < 0 or pos + 64 > len(self.font_data) * 8:
            return None
        p = pos + 14
        w, h = (bits(self.font_data, p, 7), bits(self.font_data, p + 7, 7))
        p += 14
        left, top = (bits(self.font_data, p, 7), bits(self.font_data, p + 7, 7))
        left = left - 128 if left >= 64 else left
        top = top - 128 if top >= 64 else top
        p += 14
        flags = bits(self.font_data, p, 6)
        p += 6
        shadow_flags = bits(self.font_data, p, 2) << 5
        p += 2
        shadow_flags |= bits(self.font_data, p, 2) << 3
        p += 2
        shadow_flags |= bits(self.font_data, p, 3)
        p += 3
        shadow_id = bits(self.font_data, p, 9)
        p += 9
        if flags & METRIC_DIM:
            idx = bits(self.font_data, p, 8)
            p += 8
            dim = self._metric(self.dimension, idx, 'dimension')
        else:
            dim = (s32bits(self.font_data, p), s32bits(self.font_data, p + 32))
            p += 64
        if flags & METRIC_X:
            idx = bits(self.font_data, p, 8)
            p += 8
            xadj = self._metric(self.x_adjust, idx, 'x-adjust')
        else:
            xadj = (s32bits(self.font_data, p), s32bits(self.font_data, p + 32))
            p += 64
        if flags & METRIC_Y:
            idx = bits(self.font_data, p, 8)
            p += 8
            yadj = self._metric(self.y_adjust, idx, 'y-adjust')
        else:
            yadj = (s32bits(self.font_data, p), s32bits(self.font_data, p + 32))
            p += 64
        if flags & METRIC_ADV:
            idx = bits(self.font_data, p, 8)
            p += 8
            adv = self._metric(self.advance, idx, 'advance')
        else:
            adv = (s32bits(self.font_data, p), s32bits(self.font_data, p + 32))
            p += 64
        return {'w': w, 'h': h, 'left': left, 'top': top, 'flags': flags, 'shadow_flags': shadow_flags, 'shadow_id': shadow_id, 'dimension': dim, 'xadj': xadj, 'yadj': yadj, 'advance': adv, 'ptr': p}

    def glyph_for(self, char):
        cp = ord(char)
        if cp < self.first:
            return None
        code = cp - self.first
        if code >= len(self.char_map):
            return None
        code = self.char_map[code]
        if code >= len(self.glyphs):
            return None
        return self.glyphs[code]

    def bitmap(self, glyph):
        if glyph is None:
            return None
        w, h = (glyph['w'], glyph['h'])
        if not w or not h or w * h > 1000000:
            return Image.new('L', (max(1, w), max(1, h)))
        p, out = (glyph['ptr'], [])
        while len(out) < w * h:
            nib = bits(self.font_data, p, 4)
            p += 4
            if nib < 8:
                value = bits(self.font_data, p, 4)
                p += 4
                out.extend([value] * (nib + 1))
            else:
                count = 16 - nib
                for _ in range(count):
                    out.append(bits(self.font_data, p, 4))
                    p += 4
        out = out[:w * h]
        rows = [out[y * w:(y + 1) * w] for y in range(h)]
        if glyph['flags'] & 3 == BMP_V_ROWS:
            rows = [[out[x * h + y] for x in range(w)] for y in range(h)]
        elif glyph['flags'] & 3 != BMP_H_ROWS:
            raise ValueError('invalid PGF bitmap orientation')
        image = Image.new('L', (w, h))
        image.putdata([v * 17 for row in rows for v in row])
        return image

    def raster(self, char):
        glyph = self.glyph_for(char)
        if glyph is None:
            return (None, None)
        w, h = (glyph['w'], glyph['h'])
        if not w or not h:
            return (Image.new('L', (max(1, w), max(1, h))), glyph)
        p, out = (glyph['ptr'], [])
        while len(out) < w * h:
            nib = bits(self.font_data, p, 4)
            p += 4
            if nib < 8:
                value = bits(self.font_data, p, 4)
                p += 4
                out.extend([value] * (nib + 1))
            else:
                for _ in range(16 - nib):
                    out.append(bits(self.font_data, p, 4))
                    p += 4
        out = out[:w * h]
        if glyph['flags'] & 3 == BMP_V_ROWS:
            out = [out[x * h + y] for y in range(h) for x in range(w)]
        elif glyph['flags'] & 3 != BMP_H_ROWS:
            raise ValueError('invalid PGF bitmap orientation')
        image = Image.new('L', (w, h))
        image.putdata([v * 17 for v in out])
        return (image, glyph)
