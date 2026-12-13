import struct, sys

class DBin:

    def __init__(self, b):
        self.b = b
        bi = b.rfind(b'BINL')
        self.binl = bi
        h = struct.unpack_from('<12I', b, bi + 4)
        self.count, self.recsize, self.tabsize, self.unk, self.textbase, self.nstr = (h[4], h[5], h[6], h[7], h[8], h[9])
        self.strs = []
        self.offs = []
        p = self.textbase
        while p < bi:
            e = b.find(b'\x00', p)
            if e < 0:
                break
            self.strs.append(b[p:e].decode('utf-8', 'replace'))
            self.offs.append(p - self.textbase)
            p = e + 1
        self.by_off = {o: i for i, o in enumerate(self.offs)}
        self.rstart = 0
        self.noff = (self.recsize - 8) // 8
        self.recs = []
        o = self.rstart
        while o + self.recsize <= self.textbase:
            rid, flag = struct.unpack_from('<II', b, o)
            vals = struct.unpack_from('<%dQ' % self.noff, b, o + 8)
            self.recs.append((rid, flag, vals))
            o += self.recsize

    def s(self, off):
        i = self.by_off.get(off)
        return self.strs[i] if i is not None else None

    def rec_texts(self, r):
        rid, flag, vals = r
        return [self.s(v) for v in vals]
if __name__ == '__main__':
    b = open(sys.argv[1], 'rb').read()
    d = DBin(b)
    print('count', d.count, 'recsize', d.recsize, 'nstr', d.nstr, 'strs_read', len(d.strs), 'recs', len(d.recs))
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else 30
    for i, r in enumerate(d.recs[:lim]):
        print('[%4d] id=%d flag=%d %s' % (i, r[0], r[1], d.rec_texts(r)))
