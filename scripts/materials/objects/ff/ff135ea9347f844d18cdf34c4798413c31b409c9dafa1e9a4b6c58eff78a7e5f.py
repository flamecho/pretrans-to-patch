"""列出 バクダン 一个 STCM 的全部 op（紧凑），供人工比对断框。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections

def ops_of(d):
    i = d.find(b'CODE_START')
    end = struct.unpack_from('<I', d, 32)[0]
    off = i + 24
    out = []
    while off + 4 <= end and off + 4 <= len(d):
        sz = struct.unpack_from('<I', d, off)[0]
        if sz < 4 or off + sz > len(d):
            break
        out.append((off, d[off + 4:off + sz]))
        off += sz
    return out

def split(p):
    s = 0
    while len(p) - 12 * (s + 1) >= 12:
        w = struct.unpack_from('<III', p, 12 * s)
        if w[1] == 4278190080 and w[2] == 4278190080:
            s += 1
        else:
            break
    rest = p[12 * s:]
    if len(rest) < 12:
        return (s, [], None)
    if struct.unpack_from('<I', rest, len(rest) - 12)[0] != 0:
        return (s, [], None)
    cmd, flag = struct.unpack_from('<II', rest, len(rest) - 8)
    mid = rest[:-12]
    recs, j = ([], 0)
    while j + 16 <= len(mid):
        a, b, c, L = struct.unpack_from('<IIII', mid, j)
        if a == 0 and b == L // 4 and (c == 1) and (4 <= L <= 20000) and (j + 16 + L <= len(mid)):
            recs.append(mid[j + 16:j + 16 + L].split(b'\x00')[0].decode('cp932', 'replace'))
            j += 16 + L
        else:
            break
    if j != len(mid):
        return (s, [], None)
    return (s, recs, (cmd, flag))
d = open(sys.argv[1], 'rb').read()
ops = ops_of(d)
sp = [split(p) for off, p in ops]
cnt = collections.Counter()
for s, recs, t in sp:
    if t:
        cnt[t[0], t[1], s, len(recs)] += 1
print('#cmd/flag/slots/nrecs distribution')
for k, v in cnt.most_common(50):
    print('  cmd=%#06x flag=%#x s=%d n=%d : %d' % (k[0], k[1], k[2], k[3], v))
if len(sys.argv) > 2:
    lo, hi = (int(sys.argv[2]), int(sys.argv[3]))
    for i in range(lo, min(hi, len(ops))):
        s, recs, t = sp[i]
        if t is None:
            print('%5d @%#08x  ---  len=%d' % (i, ops[i][0], len(ops[i][1])))
        else:
            tx = ' | '.join(recs)
            print('%5d @%#08x  cmd=%#04x flag=%#x s=%d n=%d  %s' % (i, ops[i][0], t[0], t[1], s, len(recs), tx))
