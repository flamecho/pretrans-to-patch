"""CDAR reader with auto-detected entry-table alignment.

The shared tools/cdar.py assumes the entry table is aligned to 0x10 after the
hash array.  For 'Unmei no Labyrinth' (PSP) the table starts immediately at
16 + 4*count (0x86BC), so that alignment shifts everything by 4 bytes and
produces absurd offsets.  This reader validates candidate bases by checking
that entries are monotonic and inside the file.
"""
import struct
import zlib

class CDAR:

    def __init__(self, path):
        self.path = path
        self.f = open(path, 'rb')
        hdr = self.f.read(16)
        magic, unk1, cnt, unk2 = struct.unpack('<4sIII', hdr)
        if magic != b'CDAR':
            raise ValueError('not a CDAR file: %r' % magic)
        self.unk1, self.count, self.unk2 = (unk1, cnt, unk2)
        self.f.seek(0, 2)
        self.file_size = self.f.tell()
        self.entries = None
        self.hash_arr = self.f.read()
        after_hashes = 16 + 4 * cnt
        for base in (after_hashes, after_hashes + 15 & ~15):
            self.f.seek(base)
            raw = self.f.read(12 * cnt)
            if len(raw) < 12 * cnt:
                continue
            ents = []
            ok = True
            prev = -1
            for i in range(cnt):
                o, d, s = struct.unpack_from('<III', raw, 12 * i)
                if o < prev or o > self.file_size or s > self.file_size:
                    ok = False
                    break
                prev = o
                ents.append((o, d, s))
            if ok and ents:
                self.entries = ents
                self.entry_base = base
                break
        if self.entries is None:
            raise ValueError('could not locate entry table')

    def raw(self, i):
        o, d, s = self.entries[i]
        self.f.seek(o)
        return self.f.read(s)

    def data(self, i):
        o, d, s = self.entries[i]
        self.f.seek(o)
        blob = self.f.read(s)
        if len(blob) >= 2 and blob[0] == 120:
            try:
                return zlib.decompress(blob)
            except Exception:
                try:
                    return zlib.decompressobj().decompress(blob)
                except Exception:
                    pass
        return blob

    def is_compressed(self, i):
        o, d, s = self.entries[i]
        return d != s
if __name__ == '__main__':
    import sys
    a = CDAR(sys.argv[1])
    print('count=%d entry_base=0x%x file=%d' % (a.count, a.entry_base, a.file_size))
