"""Strict Utage book reader; source offsets and complete cache are preserved."""
import struct

class Reader:

    def __init__(self, raw):
        self.raw = raw
        self.pos = 0
        self.strings = []

    def u32(self):
        assert self.pos + 4 <= len(self.raw)
        value, = struct.unpack_from('<I', self.raw, self.pos)
        self.pos += 4
        return value

    def string(self):
        start = self.pos
        n = self.u32()
        end = self.pos + n
        assert end <= len(self.raw)
        value = self.raw[self.pos:end].decode('utf8')
        self.pos = end + 3 & ~3
        assert not any(self.raw[end:self.pos])
        self.strings.append(dict(start=start, end=self.pos, value=value))
        return value

    def cells(self):
        n = self.u32()
        assert n < 1000
        return [self.string() for _ in range(n)]

def parse(raw):
    r = Reader(raw)
    header = [r.u32() for _ in range(7)]
    name = r.string()
    ver = r.u32()
    nsheet = r.u32()
    assert nsheet < 1000
    sheets = []
    for _ in range(nsheet):
        n = r.u32()
        assert n < 100000
        rows = []
        for j in range(n):
            index = r.u32()
            cells = r.cells()
            empty = r.u32()
            comment = r.u32()
            rows.append(dict(index=index, cells=cells, empty=empty, comment=comment))
        sn = r.string()
        stype = r.u32()
        textlen = r.u32()
        hrow = r.u32()
        ni = r.u32()
        assert ni < 100000
        indices = [r.u32() for _ in range(ni)]
        nc = r.u32()
        assert nc == ni, (name, nc, ni)
        cache = [r.cells() for _ in range(nc)]
        sheets.append(dict(name=sn, type=stype, text_length=textlen, header_row=hrow, rows=rows, indices=indices, cache=cache))
    assert r.pos == len(raw), (name, r.pos, len(raw))
    return dict(name=name, ver=ver, sheets=sheets, strings=r.strings, decoded_to_eof=True)
