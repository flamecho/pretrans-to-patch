"""Read CDAR v4 members through bounded random-access reads, verifying zlib sizes."""
from pathlib import Path
import struct
import zlib

def zlib_header(data):
    return len(data) >= 2 and data[0] & 15 == 8 and (data[0] >> 4 <= 7) and ((data[0] << 8 | data[1]) % 31 == 0)

class CDAR:

    def __init__(self, path):
        self.path = Path(path)
        self.f = self.path.open('rb')
        self.size = self.path.stat().st_size
        header = self._read(0, 16)
        assert header[:4] == b'CDAR'
        self.version, self.count, self.unknown = struct.unpack_from('<3I', header, 4)
        assert self.version == 4 and 0 < self.count < 100000
        self.hashes = list(struct.unpack('<' + str(self.count) + 'I', self._read(16, 4 * self.count)))
        after = 16 + 4 * self.count
        possibilities = []
        for base in dict.fromkeys((after, after + 15 & ~15)):
            if base + 12 * self.count > self.size:
                continue
            values = list(struct.iter_unpack('<3I', self._read(base, 12 * self.count)))
            last = base + 12 * self.count
            if all((off >= last and off + size <= self.size for off, raw_size, size in values)):
                if all((a[0] + a[2] <= b[0] for a, b in zip(values, values[1:]))):
                    possibilities.append((base, values))
        assert len(possibilities) == 1, (self.path, len(possibilities))
        self.base, self.entries = possibilities[0]

    def _read(self, offset, size):
        self.f.seek(offset)
        data = self.f.read(size)
        assert len(data) == size
        return data

    def raw(self, index):
        off, raw_size, size = self.entries[index]
        return self._read(off, size)

    def peek(self, index, size=128):
        off, raw_size, stored = self.entries[index]
        data = self._read(off, min(stored, max(size, 512)))
        if zlib_header(data):
            try:
                return zlib.decompressobj().decompress(data, size)
            except zlib.error:
                pass
        return data[:size]

    def data(self, index):
        raw = self.raw(index)
        off, raw_size, size = self.entries[index]
        if zlib_header(raw):
            try:
                obj = zlib.decompressobj()
                data = obj.decompress(raw, raw_size + 1)
                assert obj.eof and len(data) == raw_size and (not any(obj.unused_data))
                return data
            except (zlib.error, AssertionError):
                if raw_size != size:
                    raise
        assert raw_size == size, (index, raw_size, size)
        return raw

    def close(self):
        self.f.close()
