"""STCM2L 指令链验证：试 [op][argc][len] 两种 len 语义，报到断点。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
A4 = lambda n: n + 3 & ~3

def walk(d, include_hdr):
    o = d.find(b'CODE_START_') + 16
    n = len(d)
    recs = []
    while o + 12 <= n:
        op, argc, ln = struct.unpack_from('<3I', d, o)
        adv = ln if include_hdr else 12 + ln
        if ln < 12 or ln % 4 or o + adv > n or (argc > 64):
            break
        recs.append((o, op, argc, ln))
        o += adv
    return (recs, o)
d = open(sys.argv[1], 'rb').read()
for inc in (True, False):
    recs, end = walk(d, inc)
    c = collections.Counter((op for _, op, _, _ in recs))
    print('include_hdr=%s recs=%d end=0x%x/%d  top=%s' % (inc, len(recs), end, len(d), [(hex(k), v) for k, v in c.most_common(6)]))
    print('   first8', [(hex(o), hex(op), a, hex(l)) for o, op, a, l in recs[:8]])
    if recs:
        o, op, a, l = recs[-1]
        print('   last', hex(o), hex(op), a, hex(l))
