raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, re

def analyze(fn):
    b = open(fn, 'rb').read()
    print('=' * 70)
    print(fn, len(b))
    bi = b.rfind(b'BINL')
    print('BINL at', hex(bi) if bi >= 0 else None)
    m = re.search(b'\\x00[\\xe3-\\xe9]', b)
    tb = m.start() if m else None
    print("first '\\x00'+jp at", hex(tb) if tb else None)
    for stride in (16, 24):
        n = (tb - 16) // stride
        recs = []
        ok = True
        for k in range(n):
            o = 16 + k * stride
            rid, flag = struct.unpack_from('<II', b, o)
            val = struct.unpack_from('<Q', b, o + 8)[0]
            recs.append((rid, flag, val))
        print('--- stride', stride, 'count', n)
        prev = None
        for i, (rid, flag, val) in enumerate(recs):
            s = ''
            if prev is None:
                pass
            print('  [%2d] id=%d flag=%d val=%d(0x%x)' % (i, rid, flag, val, val))
        print('  first 8:', recs[:8])
for fn in sys.argv[1:]:
    analyze(fn)
