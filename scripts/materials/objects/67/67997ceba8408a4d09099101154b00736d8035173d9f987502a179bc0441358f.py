"""走目录 -> 解压全部档 -> 落盘到 dec/；输出索引。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, struct, sys
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'
d = open(CAR, 'rb').read()
dirc = len(d) // 2048
BLK = 61440

def walk():
    out = []
    cur = 0
    for n in range(64):
        buf = d[cur * 2048:cur * 2048 + BLK]
        base = cur + 30
        off = 0
        while off + 6 <= len(buf):
            i, f2, sz = struct.unpack_from('<HHH', buf, off)
            if f2 == 0:
                break
            out.append((n + 1, i, f2, sz, base))
            base += sz if sz else f2
            off += 6
        nxt = base
        if nxt <= cur or nxt >= dirc:
            break
        cur = nxt
    return out

def decode(d, fs, limit):
    tab = d[fs:fs + 512]
    ent = [tab[2 * i] | tab[2 * i + 1] << 8 for i in range(256)]
    s3 = ent[0]
    s1 = ent[1]
    p = fs + 512
    out = bytearray()
    while len(out) < limit and p < len(d):
        fl = d[p]
        p += 1
        for k in range(4):
            c = fl >> 2 * k & 3
            if c == 0:
                out += d[p:p + 2]
                p += 2
            elif c == 1:
                out += struct.pack('<H', s1)
            elif c == 2:
                out += struct.pack('<H', s3)
            else:
                s1 = ent[d[p]]
                p += 1
                out += struct.pack('<H', s1)
    return (bytes(out[:limit]), p)
if __name__ == '__main__':
    fs_list = walk()
    print('dirs/files', len(fs_list))
    os.makedirs('dec', exist_ok=True)
    idx = []
    for dn, fid, f2, sz, cl in fs_list:
        st = cl * 2048
        if st >= len(d):
            continue
        hl = 512 if d[st + 512:st + 513] not in (b'',) else 0
        if d[st:st + 5] == b'STCM2':
            body = d[st:st + (sz or f2) * 2048]
            n = struct.unpack_from('<I', body, 32)[0]
            body = body[:n]
            kind = 'plain'
        else:
            lim = 2048
            o, p = decode(d, st, 64)
            if o[0:5] != b'STCM2':
                idx.append((dn, fid, f2, sz, cl, 0, 'skip'))
                continue
            n = struct.unpack_from('<I', o, 32)[0]
            if not 256 < n < 4194304:
                idx.append((dn, fid, f2, sz, cl, 0, 'badsize%x' % n))
                continue
            body, p = decode(d, st, n)
            kind = 'dec'
        fn = 'dec/d%d_%05d_%03d.bin' % (dn, fid, cl)
        open(fn, 'wb').write(body)
        idx.append((dn, fid, f2, sz, cl, len(body), kind))
    with open('dec/index.txt', 'w', encoding='utf-8') as f:
        f.write('dir id f2 sz clk outlen kind file\n')
        for r in idx:
            f.write('%d %d %d %d %d %d %s\n' % r[:7])
    from collections import Counter
    print(Counter((r[6] for r in idx)))
    for r in idx[:12]:
        print(r)
