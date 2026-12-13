raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, dec, re
from swftext import Bits
D = dec.D

def sprite_body(sid):
    for code, o, l in dec.TAGS:
        if code == 39 and struct.unpack_from('<H', D, o)[0] == sid:
            return D[o + 4:o + l]
    return None

def parse_place(buf, b, ln):
    fl = buf[b]
    q = b + 1
    depth = struct.unpack_from('<H', buf, q)[0]
    q += 2
    cid = None
    if fl & 2:
        cid = struct.unpack_from('<H', buf, q)[0]
        q += 2
    mat = None
    if fl & 4:
        r = Bits(buf[b + (q - b):b + ln])
        mat = r.matrix()
    return (fl, depth, cid, mat)

def timeline(sid):
    """Yield (frame, event, payload) for a sprite timeline."""
    buf = sprite_body(sid)
    p = 0
    fr = 1
    ev = []
    while p < len(buf) - 1:
        h = struct.unpack_from('<H', buf, p)[0]
        p += 2
        code = h >> 6
        l = h & 63
        if l == 63:
            l = struct.unpack_from('<I', buf, p)[0]
            p += 4
        b = p
        if code == 1:
            ev.append((fr, 'show', None))
            fr += 1
        elif code == 26:
            fl, d_, cid, mat = parse_place(buf, b, l)
            ev.append((fr, 'place', (d_, cid, mat, fl)))
        elif code == 28:
            d_ = struct.unpack_from('<H', buf, b)[0]
            ev.append((fr, 'remove', d_))
        elif code == 43:
            e = buf.index(b'\x00', b)
            ev.append((fr, 'label', buf[b:e].decode('utf-8', 'replace')))
        p += l
    return ev
NAME = re.compile("^[A-Z][A-Z0-9 \\'\\.\\-]{0,15}:$")

def text_of(cid):
    recs = dec.TEXTS[cid][2]
    parts = []
    for f, y, x, h, g in recs:
        parts.append(dec.dec_glyphs(f, g))
    return ' '.join((p for p in parts if p))
