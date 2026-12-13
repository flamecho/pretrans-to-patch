raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, sys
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
q, hd = [t for t in tobs if t[0] == 1512732][0]
ss = strtab(q, hd)
n = len(ss)
code = d[q + 32:q + hd[4]]
TERM = {(3, 9), (2, 49), (2, 210)}
cur = []
out = []
i = 0
while i + 4 <= len(code):
    if code[i] == 3 and code[i + 1] == 1 and (code[i + 2] == 7) and (code[i + 3] == 0):
        idx = struct.unpack_from('<H', code, i + 4)[0]
        cur.append(ss[idx] if idx < n else '?')
        i += 6
        continue
    op = (code[i], code[i + 1])
    if op in TERM:
        if cur:
            out.append(''.join(cur))
            cur = []
    i += 2 if op[0] in (1, 11, 15, 21) else 4
    if op == (3, 9):
        i += 2
if cur:
    out.append(''.join(cur))
for s in out[:40]:
    print(repr(s))
print('boxes', len(out))
