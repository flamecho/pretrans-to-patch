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
OPEN = '｢「『'
CLOSE = '｣」』'
bd = collections.Counter()
it = collections.Counter()
nbd = nit = 0
samples = []
for q, hd in tobs:
    ss = strtab(q, hd)
    n = len(ss)
    code = d[q + 32:q + hd[4]]
    r = []
    for m in re.finditer(b'\\x03\\x01\\x07\\x00', code):
        o = m.start()
        idx = struct.unpack_from('<H', code, o + 4)[0]
        if idx < n:
            r.append((o, idx))
    for i in range(len(r) - 1):
        a, ia = r[i]
        b, ib = r[i + 1]
        sa, sb = (ss[ia], ss[ib])
        if VAG.search(sa) or VAG.search(sb):
            continue
        g = code[a + 6:b]
        isbd = sa.rstrip()[-1:] in CLOSE or sb.lstrip()[:1] in OPEN
        sig = g.hex()
        (bd if isbd else it)[sig] += 1
        if isbd:
            nbd += 1
        else:
            nit += 1
print('boundary gaps', nbd, 'intra gaps', nit)
print('--- top intra ---')
for k, v in it.most_common(12):
    print('%5d %s' % (v, k[:34]))
print('--- top boundary ---')
for k, v in bd.most_common(12):
    print('%5d %s' % (v, k[:34]))
