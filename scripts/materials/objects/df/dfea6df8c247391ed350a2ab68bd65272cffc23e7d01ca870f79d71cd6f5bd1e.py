raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, sys, re, glob, os
OPLEN = {}
for o in (1, 4, 5, 7, 8, 10, 11, 12, 13, 23, 28, 39, 41, 42, 45, 47, 55, 56, 57, 59, 60, 61, 62, 68, 71, 77):
    OPLEN[o] = 0
for o in (3, 50, 52):
    OPLEN[o] = 1
OPLEN[49] = 2
OPLEN[43] = 2
for o in (48, 54, 63):
    OPLEN[o] = 4

def blocks(b):
    p = 16
    out = {}
    while p + 8 <= len(b):
        t = b[p:p + 4]
        sz = struct.unpack_from('<I', b, p + 4)[0]
        if sz <= 0:
            break
        out[t] = (p, sz)
        p += sz
    return out

def strpool(b, bl):
    p, sz = bl[b'STR ']
    seg = b[p + 12:p + sz]
    out = []
    off = 0
    while off < len(seg):
        e = seg.find(b'\x00', off)
        if e < 0:
            e = len(seg)
        out.append((off, seg[off:e].decode('cp932', 'replace')))
        off = e + 1
    return (seg, out)

def stbl(b, bl):
    p, sz = bl[b'STBL']
    n = struct.unpack_from('<I', b, p + 8)[0]
    return (list(struct.unpack_from('<%dI' % ((sz - 12) // 4), b, p + 12)), n)

def decode(b, bl):
    p, sz = bl[b'CODE']
    code = b[p + 8:p + sz]
    ins = []
    i = 0
    while i < len(code):
        if code[i] != 195:
            ins.append((i, None, b'\x00'))
            i += 1
            continue
        op = code[i + 1]
        L = OPLEN.get(op, 0)
        opv = code[i + 2:i + 2 + L]
        ins.append((i, op, opv))
        i += 2 + L
    return (code, ins)
if __name__ == '__main__':
    f = sys.argv[1]
    b = open(f, 'rb').read()
    bl = blocks(b)
    pool, ss = strpool(b, bl)
    tbl, n = stbl(b, bl)
    code, ins = decode(b, bl)
    print('blocks', {k.hex(): (hex(v[0]), v[1]) for k, v in bl.items()})
    print('pool strings', len(ss), 'stbl n', n, 'len', len(tbl))
    print('ins', len(ins), 'bad', sum((1 for x in ins if x[1] is None)))
    c = collections.Counter((x[1] for x in ins))
    print('ops', [(hex(k) if k else 'BAD', v) for k, v in c.most_common(20)])
    for o in (48, 54, 63):
        vals = [struct.unpack('<I', x[2])[0] for x in ins if x[1] == o]
        inr = [v for v in vals if all((0 <= v < len(pool) for _ in [0]))]
        print('op %02x n=%d min=%d max=%d inpool=%d' % (o, len(vals), min(vals) if vals else -1, max(vals) if vals else -1, len(inr)))
