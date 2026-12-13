raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections, sys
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

def ilen(code, i):
    g = code[i]
    if g == 1:
        return 4 if code[i + 1] == 66 else 2
    if g == 2:
        return 4
    if g == 3:
        return 6
    if g == 4:
        return 8
    return 2
VAG = re.compile('\\.vag$', re.I)

def stream(q, hd):
    ss = strtab(q, hd)
    n = len(ss)
    cl = hd[4] - 32
    code = d[q + 32:q + hd[4]]
    out = []
    i = 0
    while i < cl:
        L = ilen(code, i)
        b = code[i:i + L]
        if b[0] == 3 and b[1] == 1 and (i + L <= cl):
            a1, a2 = struct.unpack_from('<HH', b, 2)
            if a2 < n:
                kind = 'V' if VAG.search(ss[a2]) else 'T'
                out.append((kind, a1, a2, ss[a2], i))
                i += L
                continue
        out.append(('o', b[0], b[1], b.hex(), i))
        i += L
    return (ss, out)
gaps = collections.Counter()
ex = collections.defaultdict(list)
for q, hd in tobs:
    ss, ts = stream(q, hd)
    T = [(k, t) for k, t in enumerate(ts) if t[0] in 'TV']
    for (k1, a), (k2, b) in zip(T, T[1:]):
        if a[0] != 'T' or b[0] != 'T':
            continue
        g = tuple((x[3] for x in ts[k1 + 1:k2]))
        sig = tuple(('V' if x[3].startswith('0301') else x[3][:4] for x in ts[k1 + 1:k2]))
        gaps[sig] += 1
        if len(ex[sig]) < 3:
            ex[sig].append((a[2], b[2]))
print('distinct sig', len(gaps))
for s, c in gaps.most_common(15):
    print(c, s, ex[s])
