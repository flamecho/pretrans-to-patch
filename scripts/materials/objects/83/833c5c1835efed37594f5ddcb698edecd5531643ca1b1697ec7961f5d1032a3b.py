raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
tobs = []
for m in re.finditer(b'tob\\x00', d):
    q = m.start()
    hd = struct.unpack('<8I', d[q:q + 32])
    if 32 < hd[1] <= len(d) - q and hd[4] < hd[1] and (hd[7] <= hd[1]):
        tobs.append((q, hd))

def strtab(p, h):
    seg = bytes((v ^ 218 for v in d[p + h[4]:p + h[7]]))
    out = []
    off = 0
    while off < len(seg):
        e = seg.find(b'\x00', off)
        if e < 0:
            break
        out.append(seg[off:e].decode('cp932', 'replace'))
        off = e + 1 + 3 & ~3
    return out
VAG = re.compile('\\.vag$', re.I)
FILL = {bytes.fromhex(x) for x in ('0336ffffffff', '054f0000000000000000', '044c000000000000')}

def lines_of(q, hd):
    ss = strtab(q, hd)
    n = len(ss)
    code = d[q + 32:q + hd[4]]
    r = []
    for m in re.finditer(b'\\x03\\x01\\x07\\x00', code):
        o = m.start()
        idx = struct.unpack_from('<H', code, o + 4)[0]
        if idx < n:
            r.append((o, idx, ss[idx]))
    return (ss, code, r)

def evaluate(pred, name):
    nb = 0
    nl = 0
    one = 0
    sents = 0
    mx = 0
    bad = 0
    sizes = collections.Counter()
    for q, hd in tobs:
        ss, code, r = lines_of(q, hd)
        cur = []
        for i, (o, idx, s) in enumerate(r):
            cur.append(s)
            nxt = r[i + 1][0] if i + 1 < len(r) else len(code)
            g = code[o + 6:nxt]
            term = i == len(r) - 1 or pred(g)
            if term:
                nb += 1
                sizes[len(cur)] += 1
                if len(cur) == 1:
                    one += 1
                if re.search('[。！？!?…‥」』]$', cur[-1]):
                    sents += 1
                mx = max(mx, len(cur))
                nl += len(cur)
                cur = []
        if cur:
            nb += 1
            sizes[len(cur)] += 1
    print('%-22s boxes=%5d lines=%5d avg=%.2f 1line=%4.1f%% max=%2d endpunct=%.1f%%' % (name, nb, nl, nl / nb, 100 * one / nb, mx, 100 * sents / nb))
    print('   sizes', sorted(sizes.items())[:8])

def p_none(g):
    return False

def p_nonfill(g):
    return not (len(g) == 0 or any((g == f for f in FILL)))

def p_0215(g):
    return b'\x02\x15' in g or b'\x01B' in g or b'\x01Q' in g or (b'\x01A' in g) or (b'\x01!' in g)

def p_0305(g):
    return b'\x03\x05' in g

def p_0231(g):
    return b'\x021' in g

def p_0305_0231_combo(g):
    return b'\x03\x05' in g and b'\x021' in g
evaluate(p_none, 'all-merged')
evaluate(p_nonfill, 'non-filler gap')
evaluate(p_0215, '02 15/01 4x/01 21')
evaluate(p_0305, '03 05')
evaluate(p_0231, '02 31')
evaluate(p_0305_0231_combo, '03 05 + 02 31')
