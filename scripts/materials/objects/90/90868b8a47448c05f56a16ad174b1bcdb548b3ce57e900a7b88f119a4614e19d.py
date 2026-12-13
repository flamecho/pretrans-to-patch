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
q, hd = [t for t in tobs if t[0] == 1512732][0]
ss = strtab(q, hd)
n = len(ss)
code = d[q + 32:q + hd[4]]
cnt = collections.Counter()
tot = 0
hits = []
i = 0
while i + 6 <= len(code):
    if code[i] == 3 and code[i + 1] == 1:
        idx = struct.unpack_from('<H', code, i + 4)[0]
        if idx < n:
            cnt[code[i + 2]] += 1
            tot += 1
            hits.append((i, code[i + 2], idx))
    i += 1
print('total', tot, 'distinct idx', len(set((h[2] for h in hits))))
print(cnt.most_common(10))
print(hits[:8])
