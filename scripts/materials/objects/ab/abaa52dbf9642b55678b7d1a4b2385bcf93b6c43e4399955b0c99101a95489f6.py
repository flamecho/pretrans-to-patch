raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, collections
d = open(sys.argv[1], 'rb').read()
export = struct.unpack_from('<I', d, 32)[0]

def srec(p, np_, ln, k):
    if k >= np_:
        return None
    q = struct.unpack_from('<I', d, p + 16 + 12 * k)[0]
    if not p < q < p + ln - 16:
        return None
    a, b, c, L = struct.unpack_from('<4I', d, q)
    if c != 1 or b != L // 4 or (not 0 < L < 16384) or (q + 16 + L > len(d)):
        return None
    raw = d[q + 16:q + 16 + L]
    if L == 4:
        return ('BIN', a)
    try:
        s = raw.split(b'\x00')[0].decode('utf-8')
    except Exception:
        return None
    return ('STR', s)

def text(p, np_, ln):
    r = srec(p, np_, ln, 0)
    if r and r[0] == 'STR':
        return r[1]
    return None
ins = []
p = d.find(b'CODE_START_') + 12
while p < export:
    ic, op, np_, ln = struct.unpack_from('<4I', d, p)
    if ln < 16 or ln % 4 or p + ln > len(d) or (np_ > 256):
        break
    ins.append((p, ic, op, np_, ln))
    p += ln
print('total instrs', len(ins))
hist = collections.Counter(((ic, op) for p, ic, op, np_, ln in ins))
for (ic, op), n in hist.most_common(40):
    idxs = [i for i, t in enumerate(ins) if t[1] == ic and t[2] == op][:3]
    ctx = []
    for i in idxs:
        nxt = ins[i + 1] if i + 1 < len(ins) else None
        ctx.append('op=%#x' % ins[i][2] + (' next=' + hex(nxt[2]) + ('"%s"' % text(nxt[0], nxt[3], nxt[4]) if text(nxt[0], nxt[3], nxt[4]) else '') if nxt else ''))
    print('%#06x ic=%d n=%-5d %s' % (op, ic, n, ' | '.join(ctx)))
