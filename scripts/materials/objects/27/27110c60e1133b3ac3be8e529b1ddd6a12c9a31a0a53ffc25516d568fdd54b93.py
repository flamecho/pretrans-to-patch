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
VAG = re.compile('\\.vag$', re.I)

def lines_of(q, hd):
    ss = strtab(q, hd)
    n = len(ss)
    code = d[q + 32:q + hd[4]]
    r = []
    for m in re.finditer(b'\\x03\\x01\\x07\\x00', code):
        o = m.start()
        idx = struct.unpack_from('<H', code, o + 4)[0]
        if idx < n:
            r.append((o, idx, ss[idx]))
    return (ss, code, r)
sizes = collections.Counter()
zero = 0
boxes = 0
badeq = 0
maxl = 0
tot = 0
for q, hd in tobs:
    ss, code, r = lines_of(q, hd)
    cur = []
    for o, idx, s in r:
        if VAG.search(s):
            if cur:
                sizes[len(cur)] += 1
                boxes += 1
                maxl = max(maxl, len(cur))
                tot += len(cur)
                cur = []
            else:
                zero += 1
        else:
            cur.append(s)
    if cur:
        sizes[len(cur)] += 1
        boxes += 1
        maxl = max(maxl, len(cur))
        tot += len(cur)
print('vag-split: boxes=%d lines=%d avg=%.2f max=%d zeroVag=%d' % (boxes, tot, tot / boxes, maxl, zero))
print(' sizes', sorted(sizes.items())[:10], 'tail', sorted(sizes.items())[-4:])
