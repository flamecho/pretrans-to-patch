raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re, collections
u = lambda d, o: struct.unpack_from('<I', d, o)[0]

def walk(d):
    i = d.find(b'CODE_START_')
    o = i + 12
    out = []
    while o + 16 <= len(d):
        ic, op, np_, ln = (u(d, o), u(d, o + 4), u(d, o + 8), u(d, o + 12))
        if ln < 16 or o + ln > len(d) or np_ > 16:
            break
        out.append((o, ic, op, np_, ln, tuple((u(d, o + 16 + 12 * j) for j in range(np_)))))
        o += ln
    return out

def txt(d, p):
    if not 0 < p < len(d) - 16:
        return None
    a, b, c, L = (u(d, p), u(d, p + 4), u(d, p + 8), u(d, p + 12))
    if a != 0 or c != 1 or L > 4096 or (b != L // 4) or (p + 16 + L > len(d)):
        return None
    try:
        return d[p + 16:p + 16 + L].decode('cp932')
    except:
        return None
d = open('story/SCRIPT/104.DAT', 'rb').read()
ins = walk(d)
print('ins', len(ins))
TEXT, NAME = (221708, 221420)
idx = [i for i, (o, ic, op, np_, ln, ps) in enumerate(ins) if ic == 1 and op == TEXT]
print('text idx', len(idx), 'first', idx[:5])
st = idx[0]
for i in ins[max(0, st - 8):st + 40]:
    o, ic, op, np_, ln, ps = i
    t = [txt(d, p) for p in ps] if ic == 1 else None
    print('%06x ic=%d op=%#x np=%d len=%#x' % (o, ic, op, np_, ln), [x for x in t or [] if x] or ps)
