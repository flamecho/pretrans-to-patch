import struct, sys, json, os

class Bits:

    def __init__(self, data, pos=0):
        self.d = data
        self.bitpos = pos * 8

    def read(self, n):
        end = self.bitpos + n
        sb = self.bitpos >> 3
        nb = (end - (sb << 3) + 7) // 8
        v = int.from_bytes(self.d[sb:sb + nb], 'big')
        shift = nb * 8 - (end - (sb << 3))
        v = v >> shift & (1 << n) - 1
        self.bitpos = end
        return v

    def align(self):
        self.bitpos = self.bitpos + 7 & ~7

    def bytepos(self):
        return self.bitpos >> 3

    def u8(self):
        self.align()
        v = self.d[self.bytepos()]
        self.bitpos += 8
        return v

    def u16(self):
        self.align()
        v = struct.unpack_from('<H', self.d, self.bytepos())[0]
        self.bitpos += 16
        return v

    def s16(self):
        self.align()
        v = struct.unpack_from('<h', self.d, self.bytepos())[0]
        self.bitpos += 16
        return v

    def u32(self):
        self.align()
        v = struct.unpack_from('<I', self.d, self.bytepos())[0]
        self.bitpos += 32
        return v

    def rect(self):
        self.align()
        nb = self.read(5)
        for _ in range(4):
            self.read(nb)
        self.align()
        return nb

    def string(self, enc='utf-8'):
        self.align()
        b = self.bytepos()
        e = self.d.index(b'\x00', b)
        s = self.d[b:e]
        self.bitpos = (e + 1) * 8
        return s.decode(enc, 'replace')

def parse_tags(fn):
    d = open(fn, 'rb').read()
    pos = 8
    nbits = d[pos] >> 3
    pos += (5 + nbits * 4 + 7) // 8
    pos += 4
    tags = []
    while pos + 2 <= len(d):
        th = struct.unpack_from('<H', d, pos)[0]
        pos += 2
        code = th >> 6
        ln = th & 63
        if ln == 63:
            ln = struct.unpack_from('<I', d, pos)[0]
            pos += 4
        tags.append((code, pos, ln))
        pos += ln
    return (d, tags)

def edit_text(data, off, ln):
    b = Bits(data, off)
    cid = b.u16()
    b.rect()
    f = b.u16()
    HasText = f & 1
    WordWrap = f & 2
    Multiline = f & 4
    Password = f & 8
    ReadOnly = f & 16
    HasTextColor = f & 32
    HasMaxLength = f & 64
    HasFont = f & 128
    HasFontClass = f & 256
    AutoSize = f & 512
    HasLayout = f & 1024
    NoSelect = f & 2048
    Border = f & 4096
    WasStatic = f & 8192
    HTML = f & 16384
    UseOutlines = f & 32768
    fontid = b.u16() if HasFont else None
    fclass = b.string() if HasFontClass else None
    fh = b.u16() if HasFont or HasFontClass else None
    col = None
    if HasTextColor:
        b.align()
        col = data[b.bytepos():b.bytepos() + 4]
        b.bitpos += 32
    if HasMaxLength:
        b.u16()
    if HasLayout:
        b.u8()
        b.u8()
        b.u16()
        b.u16()
    var = b.string()
    init = b.string() if HasText else ''
    return dict(cid=cid, fontid=fontid, height=fh, var=var, text=init, html=bool(HTML), multiline=bool(Multiline), readonly=bool(ReadOnly))
if __name__ == '__main__':
    fn = sys.argv[1]
    data, tags = parse_tags(fn)
    n = 0
    for code, off, ln in tags:
        if code == 37:
            try:
                e = edit_text(data, off, ln)
            except Exception as ex:
                print('ERR', off, ex)
                continue
            n += 1
            print(f"--- {n} cid={e['cid']} font={e['fontid']} h={e['height']} var={e['var']!r} html={e['html']} ml={e['multiline']} ro={e['readonly']}")
            print(repr(e['text'])[:400])
    print('total edittext', n)
