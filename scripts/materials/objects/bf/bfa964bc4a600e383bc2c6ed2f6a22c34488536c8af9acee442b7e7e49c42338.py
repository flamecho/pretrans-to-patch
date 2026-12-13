raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, collections
sys.path.insert(0, _ptp_config.value('input_440b90af8c'))
from vm3 import *

def S(seg, wo):
    o = wo * 4
    if o >= len(seg):
        return None
    e = seg.find(b'\x00', o)
    return seg[o:e].decode('cp932', 'replace') if e >= 0 else None

def istxt(b):
    return len(b) == 6 and b[1] == 75 and (b[0] == 3)

def scan(pred, name):
    nb = 0
    nl = 0
    one = 0
    mx = 0
    sizes = collections.Counter()
    empty = 0
    ml = 0
    for p, hd in tobs:
        ops, end = parse(p, hd)
        if ops is None:
            continue
        seg = seg_of(p, hd)
        cur = []
        seen = False
        for o, b in ops:
            if istxt(b):
                s = S(seg, struct.unpack_from('<H', b, 4)[0])
                if s is not None:
                    cur.append(s)
                    continue
            if pred(b):
                if cur:
                    nb += 1
                    nl += len(cur)
                    sizes[len(cur)] += 1
                elif seen:
                    empty += 1
                cur = []
                seen = True
        if cur:
            nb += 1
            nl += len(cur)
            sizes[len(cur)] += 1
    if nb:
        print('%-26s boxes=%6d lines=%6d avg=%.2f max=%2d 1line=%.1f%% empty=%d' % (name, nb, nl, nl / nb, max(sizes), 100 * sizes[1] / nb, empty))
    return

def f4f(b):
    return b[0] == 5 and b[1] == 79

def f4c(b):
    return b[0] == 4 and b[1] == 76

def f36(b):
    return b[0] == 3 and b[1] == 54

def f4a(b):
    return b[0] == 9 and b[1] == 74

def f215(b):
    return b[0] == 2 and b[1] == 21

def f41(b):
    return len(b) == 2 and b[1] == 65

def f3f(b):
    return len(b) == 2 and b[1] == 63

def ftri(b):
    return f4f(b) or f4c(b) or f36(b)

def f4f4c(b):
    return f4f(b) or f4c(b)

def f67(b):
    return b[0] == 12 and b[1] == 103

def f4b_bound(b):
    return False
for pr, nm in ((f4f, '05 4f'), (f4c, '04 4c'), (f36, '03 36'), (f4a, '09 4a'), (f215, '02 15'), (f41, '01 41'), (f3f, '01 3f'), (ftri, '4f|4c|36'), (f4f4c, '4f|4c'), (f67, '0c 67')):
    scan(pr, nm)
