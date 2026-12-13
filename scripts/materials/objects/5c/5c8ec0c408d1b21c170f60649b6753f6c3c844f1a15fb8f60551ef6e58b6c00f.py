"""バクダン★ハンダン STCM2L 指令流探测（全库统计：0xd2/0xd3/0xd4 语义验证）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, sys, struct, collections, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/tools')

def ops_of(d):
    i = d.find(b'CODE_START')
    if i < 0:
        return []
    end = struct.unpack_from('<I', d, 32)[0]
    off = i + 24
    out = []
    while off + 4 <= end and off + 4 <= len(d):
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

def load_cpk(path):
    from cpk import CPK
    c = CPK(path)
    ents = sorted([e for e in c.entries if e['name'] and e['name'].isdigit()], key=lambda e: int(e['name']))
    out = {}
    for e in ents:
        d = c.raw(e)
        if d[:4] == b'STCM':
            out[e['name']] = d
    return out

def main():
    files = load_cpk(sys.argv[1])
    print('stcm files', len(files))
    cnt = collections.Counter()
    n_d4 = n_follow = 0
    name_len = collections.Counter()
    for nm, d in files.items():
        sp = [split(p) for p in ops_of(d)]
        for s, recs, t in sp:
            if t:
                cnt[t[0], t[1], s, len(recs)] += 1
        for i, (s, recs, t) in enumerate(sp):
            if t and t[0] == 212:
                n_d4 += 1
                nxt = sp[i + 1] if i + 1 < len(sp) else None
                if nxt and nxt[2] and (nxt[2][0] == 210) and (len(nxt[1]) == 1):
                    n_follow += 1
                    name_len[len(nxt[1][0])] += 1
    print('0xd4 total', n_d4, 'followed by 1-rec 0xd2:', n_follow)
    print('name len dist', sorted(name_len.items())[:20])
    print('--- (cmd,flag,slots,nrecs) top 60 ---')
    for k, v in cnt.most_common(60):
        print('  cmd=%#06x flag=%#x s=%d n=%d : %d' % (k[0], k[1], k[2], k[3], v))
main()
