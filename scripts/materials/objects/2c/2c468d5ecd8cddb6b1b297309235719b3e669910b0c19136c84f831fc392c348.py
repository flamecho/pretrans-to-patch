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

def boxes(q, hd):
    ss = strtab(q, hd)
    n = len(ss)
    code = d[q + 32:q + hd[4]]
    ops = []
    i = 0
    while i + 6 <= len(code):
        if code[i] == 3 and code[i + 1] == 1 and (code[i + 2] == 7) and (code[i + 3] == 0):
            idx = struct.unpack_from('<H', code, i + 4)[0]
            if idx < n:
                ops.append((i, idx))
        i += 1
    cur = []
    out = []
    for k, (a, ai) in enumerate(ops):
        b = ops[k + 1][0] if k + 1 < len(ops) else len(code)
        g = code[a + 6:b]
        s = ss[ai]
        if s.lower().endswith('.vag'):
            if cur:
                out.append(''.join(cur))
                cur = []
            continue
        cur.append(s)
        soft = g == b'' or (len(g) == 6 and g[0] == 3 and (g[1] == 5))
        if not soft:
            out.append(''.join(cur))
            cur = []
    if cur:
        out.append(''.join(cur))
    return [x for x in out if x]
q, hd = [t for t in tobs if t[0] == 1512732][0]
o = boxes(q, hd)
print('boxes', len(o))
for s in o[60:95]:
    print(' ', s)
