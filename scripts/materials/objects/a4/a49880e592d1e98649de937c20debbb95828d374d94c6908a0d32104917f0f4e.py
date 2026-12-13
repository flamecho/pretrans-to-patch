raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    p = m.start()
    hdr = struct.unpack('<8I', d[p:p + 32])
    if 32 < hdr[1] <= len(d) - p:
        tobs.append((p, hdr))
print('tobs', len(tobs))
cov = [(p, h[1]) for p, h in tobs]
print('sum size', sum((s for _, s in cov)), 'file', len(d))
for p, h in tobs[:6]:
    print(hex(p), h)

def strtab(p, h):
    so, eo = (h[4], h[7])
    if not 0 < so < eo <= h[1]:
        return []
    seg = bytes((v ^ 218 for v in d[p + so:p + eo]))
    out = []
    off = 0
    while off < len(seg):
        e = seg.find(b'\x00', off)
        if e < 0:
            break
        raw = seg[off:e]
        out.append(raw.decode('cp932', 'replace'))
        off = e + 1 + 3 & ~3
    return out
p, h = tobs[10]
print('=== tob', hex(p), 'size', h[1], 'strOff', h[4], 'strEnd', h[7])
ss = strtab(p, h)
print('nstr', len(ss))
for i, s in enumerate(ss[:40]):
    print(i, repr(s))
