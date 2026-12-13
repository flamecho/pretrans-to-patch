raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    q = m.start()
    hd = struct.unpack('<8I', d[q:q + 32])
    if 32 < hd[1] <= len(d) - q and hd[4] < hd[1] and (hd[7] <= hd[1]):
        tobs.append((q, hd))

def strtab(p, h):
    seg = bytes((v ^ 218 for v in d[p + h[4]:p + h[7]]))
    out = []
    off = 0
    while off < len(seg):
        e = seg.find(b'\x00', off)
        if e < 0:
            break
        out.append(seg[off:e].decode('cp932', 'replace'))
        off = e + 1 + 3 & ~3
    return out

def walk(c, base):
    """returns (ops,ok) with length=2*n"""
    i = base
    ops = []
    while i < len(c):
        n = c[i]
        if n == 0:
            return (ops, False)
        L = 2 * n
        if i + L > len(c):
            return (ops, False)
        ops.append((i, c[i:i + L]))
        i += L
    return (ops, True)
res = collections.Counter()
for p, hd in tobs:
    c = d[p:p + hd[4]]
    hit = None
    for b in range(32, 64):
        ops, ok = walk(c, b)
        if ok and ops:
            hit = b
            break
    res[hit] += 1
print('base histogram', res)
for b in (44,):
    tot = 0
    oor = 0
    nto = 0
    for p, hd in tobs:
        c = d[p:p + hd[4]]
        ops, ok = walk(c, b)
        ss = strtab(p, hd)
        n = len(ss)
        for o, op in ops:
            if op[1] == 1 and len(op) == 6 and (struct.unpack_from('<H', op, 2)[0] == 7):
                tot += 1
                if struct.unpack_from('<H', op, 4)[0] >= n:
                    oor += 1
        nto += ok
    print('base %#x ok=%d/144 text=%d oor=%d(%.2f%%)' % (b, nto, tot, oor, 100 * oor / max(tot, 1)))
