raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    q = m.start()
    hd = struct.unpack('<8I', d[q:q + 32])
    if 32 < hd[1] <= len(d) - q and hd[4] < hd[1] and (hd[7] <= hd[1]):
        tobs.append((q, hd))

def parse(p, hd, base=None):
    c = d[p:p + hd[4]]
    if base is None:
        for b in range(32, 65, 2):
            r = parse(p, hd, b)
            if r[0] is not None and len(c) - r[1] <= 4:
                return r
        return (None, 0)
    i = base
    ops = []
    while i < len(c):
        n = c[i]
        if n == 0:
            if all((b == 0 for b in c[i:])):
                return (ops, i)
            return (None, i)
        L = 2 * n
        if i + L > len(c):
            return (None, i)
        ops.append((i, c[i:i + L]))
        i += L
    return (ops, i)

def seg_of(p, hd):
    return bytes((v ^ 218 for v in d[p + hd[4]:p + hd[7]]))

def getstr(seg, wo):
    o = wo * 4
    if o < 0 or o >= len(seg):
        return None
    e = seg.find(b'\x00', o)
    if e < 0:
        return None
    return seg[o:e].decode('cp932', 'replace')
if __name__ == '__main__':
    ok = 0
    bad = []
    txt = 0
    oor = 0
    junk = 0
    for p, hd in tobs:
        ops, _ = parse(p, hd)
        if ops is None:
            bad.append(hex(p))
            continue
        ok += 1
        seg = seg_of(p, hd)
        for o, b in ops:
            if len(b) == 6 and b[1] == 1 and (b[2] == 7) and (b[3] == 0):
                txt += 1
                if getstr(seg, struct.unpack_from('<H', b, 4)[0]) is None:
                    oor += 1
    print('ok', ok, 'bad', bad[:8], len(bad))
    print('textops', txt, 'strOOR', oor)
