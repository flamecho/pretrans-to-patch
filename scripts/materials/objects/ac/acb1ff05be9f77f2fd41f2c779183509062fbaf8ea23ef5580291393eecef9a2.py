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

def stream(q, hd):
    ss = strtab(q, hd)
    n = len(ss)
    cl = hd[4] - 32
    code = d[q + 32:q + hd[4]]
    out = []
    i = 0
    while i < cl:
        L = min(ilen(code, i), cl - i)
        b = code[i:i + L]
        if b[0] == 3 and b[1] == 1:
            a1, a2 = struct.unpack_from('<HH', b, 2)
            if a2 < n:
                out.append(('V' if VAG.search(ss[a2]) else 'T', a1, a2, ss[a2], i))
                i += L
                continue
        out.append(('o', b[0], b[1], b.hex(), i))
        i += L
    return (ss, out)
preV = collections.Counter()
cnt = collections.Counter()
run = collections.Counter()
allsig = collections.Counter()
for q, hd in tobs:
    ss, ts = stream(q, hd)
    k = 0
    for i, t in enumerate(ts):
        if t[0] == 'V':
            preV[ts[i - 1][3][:4] if i else 'HEAD'] += 1
    cur = 0
    for t in ts:
        if t[0] == 'T':
            cur += 1
        elif t[0] == 'V':
            cnt[cur] += 1
            cur = 0
    run[cur] += 1
print('prev-op before V', preV.most_common(12))
print('texts per V-run', sorted(cnt.items())[:12], '... tail', sorted(cnt.items())[-5:])
print('trailing', sorted(run.items())[-5:])
