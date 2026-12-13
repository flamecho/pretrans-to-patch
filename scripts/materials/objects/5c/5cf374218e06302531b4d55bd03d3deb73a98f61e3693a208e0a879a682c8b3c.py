raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re

def find_base(b):
    for i in range(16, len(b)):
        if b[i] != 0:
            continue
        try:
            b[i:].decode('utf-8')
            return i
        except Exception:
            continue
    return None

def dump(fn, limit=None):
    b = open(fn, 'rb').read()
    base = find_base(b)
    print('=' * 70)
    print(fn, 'len', len(b), 'base', hex(base) if base else None)
    if base is None:
        return
    bi = b.rfind(b'BINL')
    end = bi if bi > base else len(b)
    p = base + 1
    n = 0
    while p < end:
        e = b.find(b'\x00', p)
        if e < 0:
            break
        s = b[p:e].decode('utf-8', 'replace')
        print('[%4d] rel=%-6d len=%-4d %r' % (n, p - base, e - p, s))
        n += 1
        p = e + 1
        if limit and n >= limit:
            break
    print('total strings:', n)
dump(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
