"""KiriKiri XP3 reader for the tagged-chunk variant (File/info/segm/adlr)."""
import struct, zlib, os, sys

class XP3:

    def __init__(self, path):
        self.path = path
        self.data = open(path, 'rb').read()
        self.files = {}
        self._parse()

    def _read_index(self):
        d = self.data
        assert d[:3] == b'XP3', d[:8]
        dir_off = struct.unpack_from('<Q', d, 11)[0]
        for k in range(0, 40):
            if d[dir_off + k] == 120 and d[dir_off + k + 1] in (1, 94, 156, 218):
                try:
                    return zlib.decompress(d[dir_off + k:])
                except Exception:
                    continue
        raise RuntimeError('no zlib index found for %s' % self.path)

    def _parse(self):
        out = self._read_index()
        p = 0
        while p + 12 <= len(out):
            tag = out[p:p + 4]
            size = struct.unpack_from('<Q', out, p + 4)[0]
            payload = out[p + 12:p + 12 + size]
            if tag != b'File':
                break
            name, segs = self._parse_file(payload)
            if name is not None:
                self.files[name] = segs
            p = p + 12 + size

    @staticmethod
    def _parse_file(payload):
        q = 0
        name = None
        segs = []
        while q + 12 <= len(payload):
            tag = payload[q:q + 4]
            size = struct.unpack_from('<Q', payload, q + 4)[0]
            sp = payload[q + 12:q + 12 + size]
            if tag == b'info':
                nlen = struct.unpack_from('<H', sp, 20)[0]
                name = sp[22:22 + nlen * 2].decode('utf-16-le', 'replace')
            elif tag == b'segm':
                for i in range(0, len(sp), 28):
                    fl, off, a, b = struct.unpack_from('<IQQQ', sp, i)
                    segs.append((off, a))
            q = q + 12 + size
        return (name, segs)

    def read(self, name):
        segs = self.files[name]
        buf = bytearray()
        for off, size in segs:
            buf += self.data[off:off + size]
        return bytes(buf)

    def extract_all(self, outdir):
        import os
        for name in self.files:
            dst = os.path.join(outdir, name.replace('/', os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f:
                f.write(self.read(name))
if __name__ == '__main__':
    x = XP3(sys.argv[1])
    print('files:', len(x.files))
    if len(sys.argv) > 2:
        x.extract_all(sys.argv[2])
        print('extracted to', sys.argv[2])
    else:
        for n, s in sorted(x.files.items()):
            tot = sum((z for _, z in s))
            print('%9d  %s  (%d seg)' % (tot, n, len(s)))
