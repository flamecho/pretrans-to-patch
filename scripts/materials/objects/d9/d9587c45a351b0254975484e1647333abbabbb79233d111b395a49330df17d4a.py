"""Minimal but strict SWF bit-level reader for DefineText / fonts."""
import struct

class Bits:

    def __init__(self, buf):
        self.b = buf
        self.bit = 0

    def n(self, k):
        v = 0
        for _ in range(k):
            byte = self.b[self.bit >> 3]
            v = v << 1 | byte >> 7 - (self.bit & 7) & 1
            self.bit += 1
        return v

    def align(self):
        self.bit = self.bit + 7 & ~7

    def byte(self):
        self.align()
        v = self.b[self.bit >> 3]
        self.bit += 8
        return v

    def u16(self):
        self.align()
        v = struct.unpack_from('<H', self.b, self.bit >> 3)[0]
        self.bit += 16
        return v

    def u32(self):
        self.align()
        v = struct.unpack_from('<I', self.b, self.bit >> 3)[0]
        self.bit += 32
        return v

    def rect(self):
        self.align()
        nb = self.n(5)
        vals = [self.n(nb) for _ in range(4)]
        self.align()
        return vals

    def matrix(self):
        self.align()
        if self.n(1):
            nb = self.n(5)
            self.n(nb)
            self.n(nb)
        if self.n(1):
            nb = self.n(5)
            self.n(nb)
            self.n(nb)
        nb = self.n(5)
        tx = self.n(nb)
        ty = self.n(nb)
        self.align()
        return (tx, ty)

def signed(v, bits):
    if v & 1 << bits - 1:
        return v - (1 << bits)
    return v

def parse_define_text(b):
    r = Bits(b)
    cid = r.u16()
    bounds = r.rect()
    r.matrix()
    gb = r.byte()
    ab = r.byte()
    recs = []
    cur_font = None
    while r.bit < len(b) * 8:
        fl = r.byte()
        if fl == 0:
            break
        y = x = 0
        h = 0
        if fl >> 7:
            if fl & 8:
                cur_font = r.u16()
            if fl & 4:
                r.u32()
            if fl & 1:
                y = signed(r.u16(), 16)
            if fl & 2:
                x = signed(r.u16(), 16)
            if fl & 64:
                h = r.u16()
        cnt = r.byte()
        gl = [r.n(gb) for _ in range(cnt)]
        adv = [r.n(ab) for _ in range(cnt)]
        r.align()
        recs.append((cur_font, y, x, h, gl))
    return (cid, bounds, gb, ab, recs, r.bit // 8)
