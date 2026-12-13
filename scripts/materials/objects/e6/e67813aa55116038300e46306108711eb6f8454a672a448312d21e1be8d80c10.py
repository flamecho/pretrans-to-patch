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
LEN = {}

def ilen(code, i):
    if i >= len(code):
        return 0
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

def dis(q, hd):
    ss = strtab(q, hd)
    n = len(ss)
    code = d[q + 32:q + hd[4]]
    out = []
    i = 0
    while i < len(code):
        L = ilen(code, i)
        b = code[i:i + L]
        out.append((i, b))
        i += L
    return (ss, code, out)
q, hd = [t for t in tobs if t[0] == 1512732][0]
ss, code, ins = dis(q, hd)
print('ins', len(ins), 'end', ins[-1][0] + len(ins[-1][1]), 'codelen', len(code))
c = collections.Counter()
for o, b in ins:
    if b[0] == 3:
        c[b[0], b[1]] += 1
print(sorted(c.items(), key=lambda x: -x[1])[:20])
EOF
