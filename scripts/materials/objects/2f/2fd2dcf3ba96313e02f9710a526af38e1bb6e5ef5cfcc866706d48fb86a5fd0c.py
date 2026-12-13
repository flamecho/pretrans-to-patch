raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('story/SCRIPT/0.DAT', 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]

def walk(d):
    i = d.find(b'CODE_START_')
    o = i + 12
    out = []
    while o + 16 <= len(d):
        ic, op, np_, ln = (u(o), u(o + 4), u(o + 8), u(o + 12))
        if ln < 16 or o + ln > len(d) or np_ > 16:
            break
        out.append((o, ic, op, np_, ln, tuple((u(o + 16 + 12 * j) for j in range(np_)))))
        o += ln
    return out

def txt(p):
    if not 32 <= p < len(d) - 16:
        return None
    L = u(p + 12)
    if L > 1024 or p + 16 + L > len(d):
        return None
    if u(p) != 0 or u(p + 8) != 1:
        return None
    try:
        return d[p + 16:p + 16 + L].decode('cp932')
    except:
        return None
ins = walk(d)
print('total ins', len(ins))
for o, ic, op, np_, ln, ps in ins[:120]:
    t = None
    if ic == 1:
        t = [txt(p) for p in ps]
    print('%04x ic=%d op=%#x np=%d len=%#x ps=%s' % (o, ic, op, np_, ln, ps), t if t else '')
