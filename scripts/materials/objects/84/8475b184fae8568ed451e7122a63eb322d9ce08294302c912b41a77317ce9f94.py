import struct, sys

def parse(b):
    bi = b.rfind(b'BINL')
    h = struct.unpack_from('<12I', b, bi + 4)
    count, recsize, tabsize, unk, tb, nstr = (h[4], h[5], h[6], h[7], h[8], h[9])
    strs = []
    offs = []
    p = tb
    while p < bi:
        e = b.find(b'\x00', p)
        if e < 0:
            break
        strs.append(b[p:e].decode('utf-8', 'replace'))
        offs.append(p - tb)
        p = e + 1
    by = {o: i for i, o in enumerate(offs)}
    noff = (recsize - 8) // 8
    recs = []
    o = 0
    while o + recsize <= tb:
        rid, flag = struct.unpack_from('<II', b, o)
        vals = struct.unpack_from('<%dQ' % noff, b, o + 8)
        recs.append((rid, flag, vals))
        o += recsize
    return dict(bi=bi, count=count, recsize=recsize, nstr=nstr, strs=strs, offs=offs, by=by, recs=recs, textbase=tb)

def rt(d, r):
    return [d['strs'][d['by'][v]] if v in d['by'] else '<%d>' % v for v in r[2]]
if __name__ == '__main__':
    fn = sys.argv[1]
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    d = parse(open(fn, 'rb').read())
    print(fn, 'count', d['count'], 'recsize', d['recsize'], 'nstr', d['nstr'], 'recs', len(d['recs']))
    for i, r in enumerate(d['recs'][:lim]):
        print('[%3d] id=%s flag=%s %s' % (i, r[0], r[1], rt(d, r)))
