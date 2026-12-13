raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, sys, collections
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    q = m.start()
    hd = struct.unpack('<8I', d[q:q + 32])
    if 32 < hd[1] <= len(d) - q and hd[4] < hd[1] and (hd[7] <= hd[1]):
        tobs.append((q, hd))
print('tobs', len(tobs))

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
    n = len(seg) // 4
    return [struct.unpack_from('<HH', seg, i * 4) for i in range(n)]
for q, hd in tobs[:3] + [t for t in tobs if t[0] == 151204]:
    cl = hd[4] - 32
    print('tob %06x size=%d code=%d strOff=%d strEnd=%d tail=%d nstr=%d' % (q, hd[1], cl, hd[4], hd[7], hd[1] - hd[7], len(strtab(q, hd))))
    lb = labels(q, hd)
    print('  labels(%d):' % len(lb), [(hex(a), hex(b)) for a, b in lb][:40])
