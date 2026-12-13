raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    q = m.start()
    hd = struct.unpack('<8I', d[q:q + 32])
    if 32 < hd[1] <= len(d) - q and hd[4] < hd[1] and (hd[7] <= hd[1]):
        tobs.append((q, hd))

def getstr(seg, wo):
    o = wo * 4
    if o >= len(seg):
        return None
    e = seg.find(b'\x00', o)
    if e < 0:
        return None
    return seg[o:e].decode('cp932', 'replace')

def parse(p, hd):
    c = d[p:p + hd[4]]
    seg = bytes((v ^ 218 for v in d[p + hd[4]:p + hd[7]]))
    for base in range(32, 64):
        i = base
        ops = []
        ok = True
        z = False
        while i < len(c):
            n = c[i]
            if n == 0:
                z = True
                break
            L = 2 * n
            if i + L > len(c):
                ok = False
                break
            ops.append((i, c[i:i + L]))
            i += L
        if not z and ok and (0 <= len(c) - i <= 8) and ops:
            return (c, seg, ops, base, i)
    return (c, seg, None, None, None)
bad = []
stat = collections.Counter()
one = collections.Counter()
n1 = collections.Counter()
txtn = 0
txtoor = 0
for p, hd in tobs:
    c, seg, ops, base, end = parse(p, hd)
    if ops is None:
        bad.append(hex(p))
        continue
    stat[base] += 1
    one[hd[1] - hd[4] - hd[7] + hd[4]] += 0
    for o, b in ops:
        if len(b) == 2:
            n1['%02x %02x' % (b[0], b[1])] += 1
        if len(b) == 6 and b[1] == 1 and (b[2] == 7) and (b[3] == 0):
            wo = struct.unpack_from('<H', b, 4)[0]
            txtn += 1
            if getstr(seg, wo) is None:
                txtoor += 1
print('ok tobs', sum(stat.values()), 'bad', len(bad), bad[:10])
print('bases', stat)
print('textops', txtn, 'oor', txtoor)
print('n=1 ops top25', n1.most_common(25))
print('n=1 opcodes', sorted(set((int(k[:2], 16) for k in n1))))
