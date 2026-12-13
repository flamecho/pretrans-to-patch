raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
sys.path.insert(0, '.')
import dis as D

def blocks(b):
    return D.blocks(b)

def start_of(bl, b):
    p, sz = bl[b'CODE']
    raw = b[p:p + sz]
    best = None
    for k in range(8, 64):
        i = raw.find(b'\xc3', k)
        if i < 0:
            break
        code = raw[i:]
        ins = D.dis(code)
        nb = sum((1 for x in ins if x[1] is None and x[2] != b'\x00'))
        if nb == 0:
            return (i, code)
    bb = None
    for k in range(8, 64):
        code = raw[k:]
        ins = D.dis(code)
        nb = sum((1 for x in ins if x[1] is None and x[2] != b'\x00'))
        if bb is None or nb < bb[0]:
            bb = (nb, k, code)
    return (bb[1], bb[2])

def load(path):
    b = open(path, 'rb').read()
    bl = blocks(b)
    k, code = start_of(bl, b)
    ins = D.dis(code)
    pool = []
    if b'STR ' in bl:
        p, sz = bl[b'STR ']
        seg = b[p + 16:p + sz]
        off = 0
        while off < len(seg):
            e = seg.find(b'\x00', off)
            if e < 0:
                e = len(seg)
            pool.append((off, seg[off:e].decode('cp932', 'replace')))
            off = e + 1
    stb = []
    if b'STBL' in bl:
        p, sz = bl[b'STBL']
        stb = list(struct.unpack_from('<%dI' % ((sz - 12) // 4), b, p + 12))
    ftb = []
    if b'FTBL' in bl:
        p, sz = bl[b'FTBL']
        for i in range((sz - 12) // 12):
            ftb.append(struct.unpack_from('<III', b, p + 12 + i * 12))
    return dict(b=b, bl=bl, k=k, code=code, ins=ins, pool=pool, stb=stb, ftb=ftb)

def pstr(M, off):
    for o, s in M['pool']:
        if o == off:
            return s
    return None

def stbl_str(M, i):
    if not 0 <= i < len(M['stb']):
        return None
    o = M['stb'][i]
    for oo, s in M['pool']:
        if oo == o:
            return s
    return None
