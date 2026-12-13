"""STCM2L 记录扫描：每指令 payload 内找 [0][L/4][1][L][utf8]，统计 op→文本。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
A4 = lambda n: n + 3 & ~3

def recs_in(buf):
    """返回 payload 内所有合法字符串记录 (相对偏移, 文本)。"""
    out = []
    o, n = (0, len(buf))
    while o + 16 <= n:
        a, l4, one, L = struct.unpack_from('<4I', buf, o)
        if a == 0 and one == 1 and (L == l4 * 4) and (4 <= L <= 8000) and (o + 16 + L <= n):
            raw = buf[o + 16:o + 16 + L]
            t = raw.rstrip(b'\x00')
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
    return (out, o)
d = open(sys.argv[1], 'rb').read()
W, end = walk(d)
print('instrs=%d end=0x%x file=0x%x' % (len(W), end, len(d)))
stat = collections.defaultdict(lambda: [0, 0, []])
for o, op, a, l, r in W:
    s = stat[op]
    s[0] += 1
    if r:
        s[1] += 1
        if len(s[2]) < 3 and any((c >= '\u3040' for _, t in r for c in t)):
            s[2].append(' / '.join((t[:36] for _, t in r)))
for op in sorted(stat, key=lambda k: -stat[k][1])[:14]:
    n, nw, ex = stat[op]
    print('op 0x%04X  n=%4d withtext=%4d  %s' % (op, n, nw, ex[0] if ex else ''))
print('--- 前 25 条含字文本')
k = 0
for o, op, a, l, r in W:
    if r and any((c >= '\u3040' for _, t in r for c in t)):
        print(' %5x op=0x%04X argc=%d nrec=%d  %s' % (o, op, a, len(r), ' / '.join((t[:30] for _, t in r))))
        k += 1
        if k >= 25:
            break
