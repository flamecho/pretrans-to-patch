"""THEDAT.CAR 目录链探测：0xf000 块内 6B 记录 [id][x][size]，按 size 推进。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
CAR = sys.argv[1]
d = open(CAR, 'rb').read()
clusters = len(d) // 2048
print('clusters', clusters, 'size', len(d))
BLK = 61440

def recs_at(cl, limit=64, skip=0):
    off = cl * 2048 + skip
    out = []
    for i in range(limit):
        p = off + 6 * i
        if p + 6 > len(d):
            break
        a, b, c = struct.unpack_from('<HHH', d, p)
        out.append((a, b, c))
        if b == 0:
            break
    return out
for rule in ('c', 'b'):
    cl = 30
    print('--- advance by field %s' % rule)
    seen = 0
    while seen < 12:
        rs = recs_at(cl)
        body = [r for r in rs if r[1] != 0]
        print('blk@cl%d off%#x  nrec=%d  first=%s last=%s' % (cl, cl * 2048, len(body), body[0] if body else None, body[-1] if body else None))
        if not body:
            break
        adv = sum((r[2] if rule == 'c' else r[1] for r in body))
        cl2 = cl + adv
        print('    -> next cl', cl2, 'off', hex(cl2 * 2048), 'adv', adv)
        if cl2 <= cl or cl2 >= clusters:
            break
        cl = cl2
        seen += 1
