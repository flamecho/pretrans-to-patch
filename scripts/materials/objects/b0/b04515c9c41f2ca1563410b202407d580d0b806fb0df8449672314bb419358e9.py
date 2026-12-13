import struct, zlib, os

class CDAR:
    """Koei CDAR v2 (PSP). table of 16-byte records + name pool."""

    def __init__(self, data):
        self.d = data
        magic, self.ver, self.cnt, self.unk = struct.unpack_from('<4sIII', data, 0)
        assert magic == b'CDAR', magic
        self.entries = []
        for base in (32, 64, 16):
            ents = []
            pool_lo = None
            for i in range(0, 200000):
                o = base + 16 * i
                if o + 16 > len(data):
                    break
                no, pk, off, sz = struct.unpack_from('<IIII', data, o)
                ents.append((no, pk, off, sz))
            self.entries = ents
            break
        cands = []
        for no, pk, off, sz in self.entries:
            if 0 < no < len(data):
                e = data.find(b'\x00', no)
                if 0 <= e < len(data) and 0 < e - no <= 64:
                    s = data[no:e]
                    if all((32 <= b < 127 for b in s)):
                        cands.append(no)
        self.pool = min(cands) if cands else None

    def nm(self, no):
        e = self.d.find(b'\x00', no)
        return self.d[no:e].decode('cp932', 'replace')

def load(path):
    return CDAR(open(path, 'rb').read())

def entry_data(c, i):
    no, pk, off, sz = c.entries[i]
    blob = c.d[off:off + sz]
    flag = pk & 255
    if flag == 2:
        try:
            return zlib.decompress(blob)
        except Exception:
            return blob
    return blob
