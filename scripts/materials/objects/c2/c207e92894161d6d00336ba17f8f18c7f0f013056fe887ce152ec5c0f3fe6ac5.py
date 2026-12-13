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
pre = collections.Counter()
post = collections.Counter()
w = collections.Counter()
tlen = collections.Counter()
for p, hd in tobs:
    ss = strtab(p, hd)
    n = len(ss)
    c = d[p + 32:p + hd[4]]
    ops = []
    i = 0
    while i < len(c):
        L = ilen(c, i)
        if i + L > len(c):
            break
        ops.append((i, c[i:i + L]))
        i += L
    for k, (o, b) in enumerate(ops):
        if b[0] == 3 and b[1] == 1 and (struct.unpack_from('<H', b, 2)[0] == 7) and (struct.unpack_from('<H', b, 4)[0] < n):
            w['w7'] += 1
            tlen[len(ss[struct.unpack_from('<H', b, 4)[0]])] += 1
            if k > 0:
                pre[ops[k - 1][1].hex(' ')] += 1
            if k + 1 < len(ops):
                nb = ops[k + 1][1]
                post[nb.hex(' ')] += 1
        elif b[0] == 3 and b[1] == 1:
            w['w%s' % struct.unpack_from('<H', b, 2)[0]] += 1
print(w)
print('--- before TEXT top 25')
for k, v in pre.most_common(25):
    print('%6d %s' % (v, k))
print('--- after TEXT top 25')
for k, v in post.most_common(25):
    print('%6d %s' % (v, k))
print('--- strlen dist top20', sorted(tlen.items())[:6], tlen.most_common(8), 'max', max(tlen))
