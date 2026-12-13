raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    p = m.start()
    hdr = struct.unpack('<8I', d[p:p + 32])
    if 32 < hdr[1] <= len(d) - p and hdr[4] < hdr[1] and (hdr[7] <= hdr[1]):
        tobs.append((p, hdr))

def strtab(p, h):
    so, eo = (h[4], h[7])
    seg = bytes((v ^ 218 for v in d[p + so:p + eo]))
    out = []
    off = 0
    while off < len(seg):
        e = seg.find(b'\x00', off)
        if e < 0:
            break
        out.append(seg[off:e].decode('cp932', 'replace'))
        off = e + 1 + 3 & ~3
    return out
info = []
for p, h in tobs:
    ss = strtab(p, h)
    name = next((s for s in ss[:4] if s.endswith('.tob')), '?')
    info.append((len(ss), p, h, name, ss))
info.sort(reverse=True)
for n, p, h, name, ss in info[:8]:
    print(n, hex(p), h[1], name)
n, p, h, name, ss = info[0]
code = d[p + 32:p + h[4]]
print('code len', len(code), 'nstr', n)
print('first strings', ss[:6])
target = n - 1
occ = [i for i in range(0, len(code) - 1, 1) if struct.unpack_from('<H', code, i)[0] == target]
print('occ of idx', target, '->', occ[:10])
for o in occ[:3]:
    print(hex(o), code[max(0, o - 16):o + 16].hex(' '))
