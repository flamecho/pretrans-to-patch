import struct, os, sys

def ops_of(d):
    end = struct.unpack_from('<I', d, 32)[0]
    i = d.find(b'CODE_START')
    off = i + 24
    out = []
    while off + 4 <= end:
        sz = struct.unpack_from('<I', d, off)[0]
        if sz < 4 or off + sz > len(d):
            break
        out.append(d[off + 4:off + sz])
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
    recs = []
    j = 0
    while j + 16 <= len(mid):
        a, b, c, L = struct.unpack_from('<IIII', mid, j)
        if a == 0 and b == L // 4 and (c == 1) and (4 <= L <= 20000) and (j + 16 + L <= len(mid)):
            recs.append(mid[j + 16:j + 16 + L].split(b'\x00')[0].decode('cp932', 'replace'))
            j += 16 + L
        else:
            break
    return (s, recs, (cmd, flag) if j == len(mid) else None)
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    ops = ops_of(d)
    a = int(sys.argv[2])
    b = int(sys.argv[3])
    for k in range(a, min(b, len(ops))):
        p = ops[k]
        s, recs, t = split(p)
        print(k, 'l=%d s=%d' % (len(p), s), 'cmd=%s' % (t and hex(t[0])), 'fl=%s' % (t and t[1]), recs)
