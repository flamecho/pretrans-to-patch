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
    if g == 9:
        return 10 if c[i + 1] == 124 else 2
    return 2
for base in (32, 40, 44, 45, 46):
    tot_b = 0
    on = 0
    txt = 0
    txtbad = 0
    bad = 0
    for p, hd in tobs:
        c = d[p + base:p + hd[4]]
        if not c:
            continue
        bounds = set()
        i = 0
        ok = True
        while i < len(c):
            L = ilen(c, i)
            if i + L > len(c):
                ok = False
                break
            bounds.add(i)
            i += L
        if not ok:
            bad += 1
            continue
        ss = strtab(p, hd)
        n = len(ss)
        for m in re.finditer(b'\\x03\\x01\\x07\\x00', c):
            o = m.start()
            if o not in bounds:
                continue
            txt += 1
            if struct.unpack_from('<H', c, o + 4)[0] >= n:
                txtbad += 1
        for lab, off in labels(p, hd):
            tot_b += 1
            if off in bounds:
                on += 1
    print('base %#x  labels=%d onBoundary=%d (%.1f%%)  textops=%d idxOOR=%d (%.1f%%) untiling=%d' % (base, tot_b, on, 100 * on / max(tot_b, 1), txt, txtbad, 100 * txtbad / max(txt, 1), bad))
