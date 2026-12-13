import struct, re

def load(path):
    d = open(path, 'rb').read()

    def walk(p):
        ents = []
        while p + 20 <= len(d):
            nm = d[p:p + 4]
            if not all((32 <= c < 127 for c in nm)):
                break
            ln, o = struct.unpack('<II', d[p + 4:p + 12])
            if o >= len(d) or ln > len(d):
                break
            ents.append((nm.decode('latin1'), ln, o))
            p += 20
        return ents
    best = []
    for st in range(64, 1024, 4):
        e = walk(st)
        if len(e) > len(best):
            best = e
    return (d, best)

def members(d, ents):
    out = []
    for nm, ln, o in ents:
        if nm != 'tSAC':
            continue
        body = d[o:o + ln]
        name = None
        for m in re.finditer(b'([\\x1a-\\x30])([\\x03-\\x14])([^\\x00-\\x1f]{3,40})\\x1c', body):
            L = m.group(2)[0]
            if m.group(1)[0] == 26 + L and len(m.group(3)) == L:
                name = m.group(3)
        typ = None
        t = body.find(b'text')
        if 0 < t < ln and body[t - 4:t - 1] == b'\x00\x00\x00' or b'\x04text' in body:
            typ = 'text'
        out.append((name, typ, ln, o))
    return out
