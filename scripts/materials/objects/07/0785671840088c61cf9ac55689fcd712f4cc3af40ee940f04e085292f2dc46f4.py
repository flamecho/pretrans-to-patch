import struct, sys
V1_INSTS = {0: 'i', 1: 'c', 2: 'i', 8: 'i', 9: 'i', 10: 'i', 23: 'i', 25: 'i', 63: 'i', 123: 'iii', 126: 'i', 127: 'ii'}

class Ent:
    __slots__ = ('pos', 'addr', 'typ')

    def __init__(s, p, a, t):
        s.pos = p
        s.addr = a
        s.typ = t

def parse(d, verbose=False):
    n = len(d)
    out = []
    stack = []
    largest = 0
    pos = 0
    traces = []

    def cstr(addr):
        if not 0 <= addr < n:
            return None
        e = d.find(b'\x00', addr)
        if e < 0:
            return None
        return d[addr:e]
    while pos + 4 <= n:
        op = struct.unpack_from('<I', d, pos)[0]
        opos = pos
        pos += 4

        def rd():
            nonlocal pos
            if pos + 4 > n:
                raise EOFError
            v = struct.unpack_from('<I', d, pos)[0]
            pos += 4
            return v
        if op == 3:
            a = pos
            v = rd()
            stack.append((a, v))
        elif op == 28:
            if stack:
                a, v = stack.pop()
                out.append(Ent(a, v, 'internal'))
                nm = cstr(v)
                if nm in (b'_SelectEx', b'_SelectExtend'):
                    pass
        elif op in (320, 323):
            if stack:
                a, v = stack.pop()
                out.append(Ent(a, v, 'message'))
                if stack:
                    a2, v2 = stack.pop()
                    out.append(Ent(a2, v2, 'name'))
        elif op == 352:
            ch = []
            while stack:
                ch.insert(0, stack.pop())
            for a, v in ch:
                out.append(Ent(a, v, 'message'))
        elif op == 325:
            if stack:
                a, v = stack.pop()
                out.append(Ent(a, v, 'message'))
                if stack:
                    a2, v2 = stack.pop()
                    out.append(Ent(a2, v2, 'name'))
        elif op == 334:
            if len(stack) >= 2:
                dest = stack.pop()
                ori = stack.pop()
                out.append(Ent(ori[0], ori[1], 'ruby'))
                out.append(Ent(dest[0], dest[1], 'ruby'))
        elif op in V1_INSTS:
            tmpl = V1_INSTS[op]
            try:
                for t in tmpl:
                    if t == 'c':
                        v = rd()
                        largest = max(largest, v)
                    else:
                        rd()
            except EOFError:
                break
        if verbose:
            traces.append((opos, op, pos))
        if pos <= opos:
            break
    return (out, traces)
if __name__ == '__main__':
    p = sys.argv[1]
    d = open(p, 'rb').read()
    out, tr = parse(d)
    print('entries', len(out))
    from collections import Counter
    print(Counter((e.typ for e in out)))

    def cstr(addr):
        e = d.find(b'\x00', addr)
        return d[addr:e]
    try:
        for e in out[:60]:
            s = cstr(e.addr).decode('cp932', 'replace')
            print(f'{e.pos:06x} {e.typ:9s} {e.addr:06x} {s!r}')
    except Exception as ex:
        print('ERR', ex)
