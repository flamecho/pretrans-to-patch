"""Cendrillon palikA STCM2L 探针：列 opcode 频度 + 文本形状。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct, collections
A4 = lambda n: n + 3 & ~3

def strings(body):
    out, o, n = ([], 0, len(body))
    while o + 16 <= n:
        a, l4, one, L = struct.unpack_from('<4I', body, o)
        if one != 1 or L % 4 or L < 4 or (o + 16 + L > n):
            break
        raw = body[o + 16:o + 16 + L].rstrip(b'\x00')
        try:
            s = raw.decode('utf-8')
        except Exception:
            break
        if A4(len(raw) + 1) != L:
            break
        out.append(s)
        o += 16 + L
    return out

def walk(d):
    i = d.find(b'CODE_START_')
    o, n, recs = (i + 16, len(d), [])
    while o + 12 <= n:
        op, np_, ln = struct.unpack_from('<3I', d, o)
        if ln < 12 or ln % 4 or o + ln > n:
            break
        recs.append((op, np_, strings(d[o + 12 + np_ * 12:o + ln])))
        o += ln
    return recs
d = open(sys.argv[1], 'rb').read()
recs = walk(d)
print('recs', len(recs), 'end@%x' % (recs and 0 or 0))
c = collections.Counter((op for op, _, _ in recs))
for op, k in c.most_common(25):
    withs = sum((1 for o, _, ss in recs if o == op and ss))
    print('  op 0x%03X  n=%5d  withstr=%5d' % (op, k, withs))
print('--- first 40 str-bearing')
for k, (op, np_, ss) in enumerate([r for r in recs if r[2]][:40]):
    print('  %3d 0x%03X np=%d %s' % (k, op, np_, ' | '.join((x[:40] for x in ss))))
