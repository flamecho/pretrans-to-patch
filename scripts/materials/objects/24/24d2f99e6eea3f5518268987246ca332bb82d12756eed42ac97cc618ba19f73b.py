"""Self-contained Koei/Ruby-Party CDAR reader.

Layout (from tools/koei/Cdar.cs, the Kuriimu plugin — authoritative):
    CdarHeader { char magic[4]="CDAR"; int unk1; int entryCount; int unk2; }   (16 B)
    u32 hashes[entryCount]                                                    (hash table)
    CdarEntry  { int offset; int decompSize; int size; }[entryCount]   (12 B each)

The entry table starts at align16(16 + entryCount*4) — NOT at a fixed 0x10.
Payloads are raw zlib streams.

API kept compatible with the previous tools/cdar.py so the rest of the pipeline
(emit_v7.py and friends) keeps working.
"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct
import zlib

class CDAR:

    def __init__(self, path=None, data=None):
        if data is None:
            with open(path, 'rb') as f:
                data = f.read()
        self.d = data
        if data[:4] != b'CDAR':
            raise ValueError('not a CDAR container')
        self.unk1, self.count, self.unk2 = struct.unpack_from('<III', data, 4)
        hash_off = 16
        entry_off = hash_off + self.count * 4 + 15 & ~15
        self.entry_off = entry_off
        self.entries = []
        for i in range(self.count):
            o, ds, s = struct.unpack_from('<iii', data, entry_off + 12 * i)
            self.entries.append((o, ds, s))

    def raw(self, i):
        o, ds, s = self.entries[i]
        return self.d[o:o + s]

    def data(self, i):
        o, ds, s = self.entries[i]
        blob = self.d[o:o + s]
        try:
            return zlib.decompress(blob)
        except Exception:
            return blob
if __name__ == '__main__':
    import sys
    c = CDAR(sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_7f55169691'))
    print('count', c.count, 'entry_off', hex(c.entry_off))
    for i in (1110, 2087, 2706):
        print('entry %d meta=%s -> data len %d' % (i, c.entries[i], len(c.data(i))))
