"""SWF (AS2) structural reader for Cliché - Critical Change.
Tags: walk; fonts: DefineFont(10)+DefineFontInfo2(62) -> glyph->codepoint.
Text: DefineText(11) TEXTRECORDs -> glyph runs.
"""
import struct, sys

class Reader:

    def __init__(self, buf, pos=0):
        self.b = buf
        self.p = pos
        self.bitpos = 0

    def u8(self):
        v = self.b[self.p]
        self.p += 1
        return v

    def u16(self):
        v = struct.unpack_from('<H', self.b, self.p)[0]
        self.p += 2
        return v

    def u32(self):
        v = struct.unpack_from('<I', self.b, self.p)[0]
        self.p += 4
        return v

    def align(self):
        if self.bitpos:
            self.p += 1
        self.bitpos = 0

    def bits(self, n):
        v = 0
        for _ in range(n):
            byte = self.b[self.p + self.bitpos // 8]
            bit = byte >> 7 - self.bitpos % 8 & 1
            v = v << 1 | bit
            self.bitpos += 1
        self.p += self.bitpos // 8
        self.bitpos %= 8
        return v

    def rect(self):
        self.align()
        n = self.bits(5)
        vals = [self.bits(n) for _ in range(4)]
        self.align()
        return vals

    def matrix(self):
        self.align()
        if self.bits(1):
            n = self.bits(5)
            [self.bits(n) for _ in range(2)]
        if self.bits(1):
            n = self.bits(5)
            [self.bits(n) for _ in range(2)]
        n = self.bits(5)
        [self.bits(n) for _ in range(2)]
        self.align()

    def string(self):
        out = b''
        while True:
            c = self.b[self.p]
            self.p += 1
            if c == 0:
                break
            out += bytes([c])
        return out.decode('utf-8', 'replace')

def parse_tags(d):
    p = 8
    r = Reader(d, 8)
    r.rect()
    r.align()
    fr = struct.unpack_from('<HH', d, r.p)
    r.p += 4
    tags = []
    while r.p < len(d) - 1:
        h = struct.unpack_from('<H', d, r.p)[0]
        r.p += 2
        code = h >> 6
        ln = h & 63
        if ln == 63:
            ln = struct.unpack_from('<I', d, r.p)[0]
            r.p += 4
        tags.append((code, r.p, ln))
        r.p += ln
        if code == 0:
            break
    return (fr, tags)

def parse_fontinfo2(body):
    r = Reader(body)
    fid = r.u16()
    nlen = r.u8()
    name = body[r.p:r.p + nlen].decode('utf-8', 'replace')
    r.p += nlen
    flags = r.u8()
    lang = r.u8()
    codes = []
    while r.p + 1 < len(body):
        codes.append(r.u16())
    return (fid, name, flags, lang, codes)

def parse_definefont_counts(body):
    r = Reader(body)
    fid = r.u16()
    off0 = r.u16()
    n = off0 // 2
    return (fid, n)

def parse_edittext(body):
    r = Reader(body)
    cid = r.u16()
    r.rect()
    r.p += 2
    fh = r.u16()
    fw = r.u16()
    flags = r.u8()
    if flags & 128:
        r.u16()
    if flags & 16:
        flags2 = r.u8()
    return cid

def parse_text(body):
    """Return list of (y, [ (fontId, [glyphs]) ]) preserving TEXTRECORD order."""
    r = Reader(body)
    cid = r.u16()
    bounds = r.rect()
    r.matrix()
    gbits = r.u8()
    abits = r.u8()
    recs = []
    while r.p < len(body):
        flags = r.u8()
        if flags == 0:
            break
        typ = flags >> 7
        if typ == 1:
            sty = flags & 15
            if sty & 8:
                fid = r.u16()
                r.string() if False else None
            if sty & 4:
                r.u32()
            if sty & 1:
                r.p += 2
                r.p += 2
            if sty & 2:
                th = r.u16()
        else:
            fid = None
        n = r.u8()
        glyphs = [r.bits(gbits) for _ in range(n)]
        adv = [r.bits(abits) for _ in range(n)]
        r.align()
        recs.append((fid, glyphs))
    return (cid, bounds, gbits, abits, recs)

def parse_fontinfo(body):
    r = Reader(body)
    fid = r.u16()
    nlen = r.u8()
    name = body[r.p:r.p + nlen].decode('utf-8', 'replace')
    r.p += nlen
    flags = r.u8()
    codes = list(body[r.p:])
    return (fid, name, flags, codes)
