import struct, sys

def parse(b):
    bi = b.rfind(b'BINL')
    if bi < 0:
        return None
    magic = b[bi:bi + 4]
    hdr = struct.unpack_from('<12I', b, bi + 4)
    count, recsize, tablesize, unk, textbase, nstr = (hdr[4], hdr[5], hdr[6], hdr[7], hdr[8], hdr[9])
    strs = []
    offs = []
    p = textbase
    for i in range(nstr):
        e = b.find(b'\x00', p)
        if e < 0:
            break
        strs.append(b[p:e].decode('utf-8', 'replace'))
        offs.append(p - textbase)
        p = e + 1
    rs = None
    if offs:
        target = struct.pack('<Q', offs[0])
        cands = []
        st = 0
        while True:
            k = b.find(target, st, textbase)
            if k < 0:
                break
            cands.append(k)
            st = k + 1
        rs = cands[0] - 8 if cands else None
    return dict(bi=bi, count=count, recsize=recsize, tablesize=tablesize, unk=unk, textbase=textbase, nstr=nstr, strs=strs, offs=offs, rstart=rs)
if __name__ == '__main__':
    for fn in sys.argv[1:]:
        b = open(fn, 'rb').read()
        r = parse(b)
        print('=' * 70)
        print(fn, len(b))
        print({k: v for k, v in r.items() if k not in ('strs', 'offs')})
        print('nstr read:', len(r['strs']), 'first offs:', r['offs'][:10])
        if r['rstart'] is not None:
            n = (r['textbase'] - r['rstart']) // r['recsize']
            print('records:', n)
            for k in range(min(n, 12)):
                o = r['rstart'] + k * r['recsize']
                rid, flag = struct.unpack_from('<II', b, o)
                noff = (r['recsize'] - 8) // 8
                os_ = struct.unpack_from('<%dQ' % noff, b, o + 8)
                print('  rec%2d @0x%04x id=%d flag=%d offs=%s' % (k, o, rid, flag, os_))
