"""Independent bounded reader for this title's revision-2 4bpp PGF samples.

No imports from the sample writer or primary PGF decoder. Not a runtime test.
"""
import struct
from pathlib import Path
from PIL import Image

class Cursor:

    def __init__(self, data, bit=0, limit=None):
        self.data = data
        self.bit = bit
        self.limit = len(data) * 8 if limit is None else limit

    def take(self, count, signed=False):
        if self.bit + count > self.limit:
            raise ValueError('PGF record overrun')
        value = 0
        for i in range(count):
            at = self.bit + i
            value |= (self.data[at // 8] >> at % 8 & 1) << i
        self.bit += count
        if signed and value & 1 << count - 1:
            value -= 1 << count
        return value

class IndependentPGF:

    def __init__(self, path):
        self.data = Path(path).read_bytes()
        d = self.data
        assert d[4:8] == b'PGF0'
        assert struct.unpack_from('<H', d, 2)[0] == 392
        assert struct.unpack_from('<ii', d, 8) == (2, 6)
        self.map_len, self.ptr_len, mbits, pbits = struct.unpack_from('<IIII', d, 16)
        self.first, self.last = struct.unpack_from('<HH', d, 182)
        off = 392
        self.tables = []
        for n in d[258:262]:
            self.tables.append([struct.unpack_from('<ii', d, off + i * 8) for i in range(n)])
            off += n * 8
        slen, sbits = struct.unpack_from('<II', d, 364)
        assert slen == 0, 'Shadow maps are outside this title-specific reader'
        off += (slen * sbits + 31) // 32 * 4
        size = (self.map_len * mbits + 31) // 32 * 4
        c = Cursor(d[off:off + size])
        self.mapping = [c.take(mbits) for _ in range(self.map_len)]
        off += size
        size = (self.ptr_len * pbits + 31) // 32 * 4
        c = Cursor(d[off:off + size])
        self.pointers = [c.take(pbits) * 4 for _ in range(self.ptr_len)]
        off += size
        self.bitmap_data = d[off:]
        assert all((a <= b for a, b in zip(self.pointers, self.pointers[1:])))
        assert self.pointers[-1] < len(self.bitmap_data)

    def glyph(self, char=None, index=None):
        if index is None:
            i = ord(char) - self.first
            if not 0 <= i < len(self.mapping):
                return None
            index = self.mapping[i]
        if not 0 <= index < len(self.pointers):
            return None
        start = self.pointers[index]
        bound = self.pointers[index + 1] if index + 1 < len(self.pointers) else len(self.bitmap_data)
        c = Cursor(self.bitmap_data, start * 8, bound * 8)
        record_bytes = c.take(14)
        assert record_bytes <= bound - start
        c.limit = (start + record_bytes) * 8
        width, height = (c.take(7), c.take(7))
        left, top = (c.take(7, True), c.take(7, True))
        flags = c.take(6)
        shadow_raw = c.take(7)
        shadow_id = c.take(9)
        metrics = []
        for mask, table in zip((4, 8, 16, 32), self.tables):
            if flags & mask:
                at = c.take(8)
                assert at < len(table)
                metrics.append(table[at])
            else:
                metrics.append((c.take(32, True), c.take(32, True)))
        pixels = []
        while len(pixels) < width * height:
            code = c.take(4)
            if code <= 7:
                value = c.take(4)
                pixels.extend([value] * (code + 1))
            else:
                pixels.extend((c.take(4) for _ in range(16 - code)))
        assert len(pixels) == width * height, 'RLE crosses bitmap boundary'
        assert (c.bit - start * 8 + 7) // 8 == record_bytes
        if width * height:
            if flags & 3 == 2:
                pixels = [pixels[x * height + y] for y in range(height) for x in range(width)]
            else:
                assert flags & 3 == 1
        image = Image.new('L', (max(1, width), max(1, height)))
        if pixels:
            image.putdata([v * 17 for v in pixels])
        return {'image': image, 'width': width, 'height': height, 'left': left, 'top': top, 'dimension': metrics[0], 'xadj': metrics[1], 'yadj': metrics[2], 'advance': metrics[3], 'shadow_raw': shadow_raw, 'shadow_id': shadow_id, 'record_bytes': record_bytes, 'record_sha_input': self.bitmap_data[start:start + record_bytes]}
