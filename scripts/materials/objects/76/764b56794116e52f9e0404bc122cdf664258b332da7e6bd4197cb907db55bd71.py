"""按 op 抽样：每 op 前若干条记录文本（J=含日文 / A=ASCII）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
A4 = lambda n: n + 3 & ~3

def recs_in(buf):
    out = []
    o, n = (0, len(buf))
    while o + 16 <= n:
        a, l4, one, L = struct.unpack_from('<4I', buf, o)
        if a == 0 and one == 1 and (L == l4 * 4) and (4 <= L <= 8000) and (o + 16 + L <= n):
            t = buf[o + 16:o + 16 + L].rstrip(b'\x00')
            if A4(len(t) + 1) == L:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s is not None and all((ord(c) >= 32 for c in s)):
                    out.append((o, s))
                    o += 16 + L
                    continue
        o += 4
    return out

def walk(d):
    o = d.find(b'CODE_START_') + 16
    n = len(d)
    out = []
    while o + 12 <= n:
        op, argc, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n or (argc > 64) or (12 + argc * 12 > ln):
            break
        out.append((o, op, argc, ln, recs_in(d[o + 12 + argc * 12:o + ln])))
        o += ln
    return out
d = open(sys.argv[1], 'rb').read()
W = walk(d)
want = [17, 3, 4294967060, 58176, 59668, 115780, 115068, 29400, 79412, 30800, 7260, 19372]
for op in want:
    got = []
    for o, o2, a, l, r in W:
        if o2 != op or not r:
            continue
        for _, t in r:
            jp = any(('\u3040' <= c <= '鿿' for c in t))
            got.append(('J' if jp else 'A') + ':' + t[:34])
        if len(got) >= 5:
            break
    print('op 0x%04X argc=%d  %s' % (op, next((a for o, o2, a, l, r in W if o2 == op), -1), ' | '.join(got[:5])))
