raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, swf
from swftext import Bits
D = open('game.swf', 'rb').read()
FR, TAGS = swf.parse_tags(D)
TBL = {}
for code, off, ln in TAGS:
    if code == 62:
        fid, name, fl, lang, codes = swf.parse_fontinfo2(D[off:off + ln])
        TBL[fid] = (name, codes)

def parse_text(b):
    r = Bits(b)
    cid = r.u16()
    r.rect()
    r.matrix()
    gb = r.byte()
    ab = r.byte()
    recs = []
    cur = None
    while r.bit < len(b) * 8:
        if len(b) * 8 - r.bit < 8:
            break
        fl = r.byte()
        if fl == 0:
            break
        y = x = 0
        h = 0
        if fl >> 7:
            if fl & 8:
                cur = r.u16()
            if fl & 4:
                r.bit += 24
                r.align()
            if fl & 1:
                y = struct.unpack('<h', struct.pack('<H', r.u16()))[0]
            if fl & 2:
                x = struct.unpack('<h', struct.pack('<H', r.u16()))[0]
            if fl & 8:
                h = r.u16()
        cnt = r.byte()
        gl = []
        for _ in range(cnt):
            gl.append(r.n(gb))
            r.n(ab)
        r.align()
        recs.append((cur, y, x, h, gl))
    return (cid, gb, ab, recs)

def dec_glyphs(fid, gl):
    codes = TBL.get(fid, (None, []))[1]
    return ''.join((chr(codes[g]) if g < len(codes) else '�' for g in gl))
TEXTS = {}
for code, off, ln in TAGS:
    if code == 11:
        cid, gb, ab, recs = parse_text(D[off:off + ln])
        TEXTS[cid] = (gb, ab, recs)

def text_of(cid):
    gb, ab, recs = TEXTS[cid]
    return recs
