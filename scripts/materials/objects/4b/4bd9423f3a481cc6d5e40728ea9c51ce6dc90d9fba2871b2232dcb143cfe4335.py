"""STCM2L：指令 arg 指针解引用取串（L0）。统计 op→正文并抽样。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
A4 = lambda n: n + 3 & ~3
JP = lambda s: any(('\u3040' <= c <= '鿿' for c in s))

def readrec(d, off):
    if off < 0 or off + 16 > len(d) or off % 4:
        return None
    a, l4, one, L = struct.unpack_from('<4I', d, off)
    if a != 0 or one != 1 or L != l4 * 4 or (not 4 <= L <= 8000) or (off + 16 + L > len(d)):
        return None
    t = d[off + 16:off + 16 + L].rstrip(b'\x00')
    if A4(len(t) + 1) != L:
        return None
    try:
        s = t.decode('utf-8')
    except Exception:
        return None
    if not all((ord(c) >= 32 for c in s)):
        return None
    return s

def walk(d):
    o = d.find(b'CODE_START_') + 16
    n = len(d)
    out = []
    while o + 12 <= n:
        op, argc, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n or (argc > 64) or (12 + argc * 12 > ln):
            break
        args = struct.unpack_from('<%dI' % (argc * 3), d, o + 12) if argc else ()
        strs = [readrec(d, args[i * 3]) for i in range(argc)]
        out.append((o, op, argc, ln, [s for s in strs if s is not None]))
        o += ln
    return out
d = open(sys.argv[1], 'rb').read()
W = walk(d)
st = collections.defaultdict(lambda: [0, 0, 0])
for o, op, a, l, ss in W:
    st[op][0] += 1
    if ss:
        st[op][1] += 1
        if any((JP(s) for s in ss)):
            st[op][2] += 1
print('instrs=%d' % len(W))
for op in sorted(st, key=lambda k: -st[k][2])[:12]:
    n, w1, w2 = st[op]
    ex = next((ss for o, o2, a, l, ss in W if o2 == op and ss and any((JP(s) for s in ss))), [])
    print('op 0x%04X n=%4d any=%4d jp=%4d  %s' % (op, n, w1, w2, ' | '.join((s[:30] for s in ex[:3]))))
print('--- 前 30 条 JP 指令')
k = 0
for o, op, a, l, ss in W:
    if ss and any((JP(s) for s in ss)):
        print(' %5x op=0x%04X argc=%d  %s' % (o, op, a, ' / '.join((s[:28] for s in ss))))
        k += 1
        if k >= 30:
            break
