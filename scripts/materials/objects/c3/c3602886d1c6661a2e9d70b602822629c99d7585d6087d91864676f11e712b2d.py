raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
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
cands = []
for q, hd in tobs:
    ss = strtab(q, hd)
    nm = next((s for s in ss[:4] if s.endswith('.tob')), '?')
    cands.append((len(ss), q, hd, nm, ss))
cands.sort()
for n, q, hd, nm, ss in cands:
    if 12 <= n <= 22:
        print('===', nm, 'nstr', n, 'code', hd[4] - 32)
        for i, s in enumerate(ss):
            print('  ', i, repr(s))
        code = d[q + 32:q + hd[4]]
        for i in range(0, len(code), 16):
            print('   %04x %s' % (i, ' '.join(('%02x' % b for b in code[i:i + 16]))))
        break
