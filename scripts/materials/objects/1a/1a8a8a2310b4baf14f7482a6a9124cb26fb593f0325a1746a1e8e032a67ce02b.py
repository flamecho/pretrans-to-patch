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

def ilen(code, i):
    g = code[i]
    if g == 1:
        return 4 if code[i + 1] in (65, 66) else 2
    if g == 2:
        return 4
    if g == 3:
        return 6
    if g == 4:
        return 8
    if g == 5:
        return 10
    if g == 9:
        return 10 if code[i + 1] == 124 else 2
    return 2
VAG = re.compile('\\.vag$', re.I)
END = re.compile('[。！？!?…‥」』）)]$')
stat = collections.defaultdict(lambda: [0, 0])
length = collections.defaultdict(list)
for q, hd in tobs:
    ss = strtab(q, hd)
    n = len(ss)
    cl = hd[4] - 32
    code = d[q + 32:q + hd[4]]
    toks = []
    i = 0
    while i < cl:
        L = min(ilen(code, i), cl - i)
        b = code[i:i + L]
        if b[0] == 3 and b[1] == 1:
            a2 = struct.unpack_from('<H', b, 4)[0]
            if a2 < n:
                toks.append(('V' if VAG.search(ss[a2]) else 'T', ss[a2], b.hex()))
                i += L
                continue
        toks.append(('o', None, b.hex()))
        i += L
    for k, t in enumerate(toks):
        if t[0] != 'o':
            continue
        j = k - 1
        while j >= 0 and toks[j][0] == 'V':
            j -= 1
        if j < 0 or toks[j][0] != 'T':
            continue
        s = toks[j][1]
        key = t[2][:4]
        stat[key][0] += 1
        if END.search(s):
            stat[key][1] += 1
rows = []
for k, (tot, hit) in stat.items():
    if tot >= 150:
        rows.append((hit / tot, tot, hit, k))
rows.sort(reverse=True)
print('%-8s %6s %6s %5s' % ('op', 'tot', 'end%', 'hit'))
for r in rows[:25]:
    print('%-8s %6d %5.1f%% %5d' % (r[3], r[1], r[0] * 100, r[2]))
print('---- low end% ----')
for r in rows[-12:]:
    print('%-8s %6d %5.1f%% %5d' % (r[3], r[1], r[0] * 100, r[2]))
