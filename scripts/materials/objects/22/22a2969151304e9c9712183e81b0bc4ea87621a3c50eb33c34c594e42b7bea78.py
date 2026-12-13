raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, sys, collections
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

def labels(p, h):
    seg = d[p + h[7]:p + h[1]]
    return [struct.unpack_from('<HH', seg, i * 4) for i in range(len(seg) // 4)]

def ilen(c, i):
    g = c[i]
    if g == 1:
        return 4 if c[i + 1] == 66 else 2
    if g == 2:
        return 4
    if g == 3:
        return 6
    if g == 4:
        return 8
    if g == 5:
        return 10
    if g in (9,):
        return 10 if c[i + 1] == 124 else 2
    return 2

def dis(p, h):
    ss = strtab(p, h)
    n = len(ss)
    c = d[p + 32:p + h[4]]
    cl = len(c)
    ops = []
    i = 0
    bad = 0
    while i < cl:
        L = ilen(c, i)
        if i + L > cl:
            bad += 1
            break
        ops.append((i, c[i:i + L]))
        i += L
    return (ss, c, ops, bad)
if __name__ == '__main__':
    q = int(sys.argv[1], 16)
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 9
    hd = [h for p, h in tobs if p == q][0]
    ss, c, ops, bad = dis(q, hd)
    lb = dict(((lab, off) for lab, off in labels(q, hd)))
    inv = {v: k for k, v in lb.items()}
    print('tob %06x code=%d ops=%d bad=%d nstr=%d' % (q, len(c), len(ops), bad, len(ss)))
    for k, (o, b) in enumerate(ops[:lim]):
        tag = ''
        if b[0] == 3 and b[1] == 1:
            a1, a2 = struct.unpack_from('<HH', b, 2)
            if a1 == 7 and a2 < len(ss):
                tag = 'TEXT "%s"' % ss[a2]
            else:
                tag = 'TEXT?w%d #%d' % (a1, a2)
        elif b[0] == 2 and b[1] == 49:
            t = struct.unpack_from('<H', b, 2)[0]
            tag = 'GOTO? label %#x -> %s' % (t, hex(lb[t]) if t in lb else '??')
        elif b[0] == 3 and b[1] == 4:
            t = struct.unpack_from('<H', b, 2)[0]
            tag = 'CALL? label %#x -> %s' % (t, hex(lb[t]) if t in lb else '??')
        elif b[0] == 3 and b[1] == 9:
            a1, a2 = struct.unpack_from('<HH', b, 2)
            tag = '03 09 %d label %#x -> %s' % (a1, a2, hex(lb[a2]) if a2 in lb else '??')
        elif b[0] == 3 and b[1] == 5:
            tag = 'WAITv %d' % struct.unpack_from('<I', b, 2)[0]
        elif b[0] == 4 and b[1] == 84:
            a1, a2, t = struct.unpack_from('<HHH', b, 2)
            tag = 'OPT %d/%d -> %s' % (a1, a2, hex(lb[t]) if t in lb else '??')
        mark = 'L%d:' % inv[o] if o in inv else ''
        print('%05x %-3s %-24s %s' % (o, mark, b.hex(' '), tag))
