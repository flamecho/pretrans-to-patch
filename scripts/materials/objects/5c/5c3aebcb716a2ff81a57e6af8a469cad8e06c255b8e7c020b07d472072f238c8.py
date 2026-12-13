"""バクダン STCM2L：严格按 キミカレ 模型拆 op，统计成败与形状。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections

def ops_of(d):
    i = d.find(b'CODE_START')
    if i < 0:
        return ([], 0, 0)
    end = struct.unpack_from('<I', d, 32)[0]
    off = i + 24
    out = []
    while off + 4 <= end and off + 4 <= len(d):
        sz = struct.unpack_from('<I', d, off)[0]
        if sz < 4 or off + sz > len(d):
            break
        out.append((off, d[off + 4:off + sz]))
        off += sz
    return (out, i + 24, off)

def split(p):
    s = 0
    while len(p) - 12 * (s + 1) >= 0:
        w = struct.unpack_from('<III', p, 12 * s)
        if w[1] == 4278190080 and w[2] == 4278190080:
            s += 1
        else:
            break
    rest = p[12 * s:]
    if len(rest) < 12:
        return (s, [], None)
    if struct.unpack_from('<I', rest, len(rest) - 12)[0] != 0:
        return (s, [], 'tail0')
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
        return (s, [], ('recmis', j, len(mid)))
    return (s, recs, (cmd, flag))

def main():
    d = open(sys.argv[1], 'rb').read()
    ops, cs, ce = ops_of(d)
    print('ops', len(ops), 'code_start', hex(cs), 'end', hex(ce), 'len', hex(len(d)))
    bad = collections.Counter()
    cmds = collections.Counter()
    shape = collections.Counter()
    for idx, (off, p) in enumerate(ops):
        s, recs, t = split(p)
        if not isinstance(t, tuple):
            bad[str(t)] += 1
            if sum(bad.values()) <= 6:
                print('BAD', idx, hex(off), 'len', len(p), t, p[:48].hex(' '))
            continue
        cmds[t[0], s, len(recs)] += 1
        shape[s, len(recs)] += 1
    print('bad', dict(bad))
    print('total ok', sum(cmds.values()))
    print('--- top (cmd,slots,nrecs) ---')
    for k, v in cmds.most_common(40):
        print('  cmd=%#x s=%d n=%d : %d' % (k[0], k[1], k[2], v))
    print('--- shape (s,nrecs) ---')
    for k, v in sorted(shape.items()):
        print('  s=%d n=%d : %d' % (k[0], k[1], v))
main()
