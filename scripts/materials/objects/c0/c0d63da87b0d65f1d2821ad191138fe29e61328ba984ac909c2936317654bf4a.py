raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys

def ops_of(d):
    i = d.find(b'CODE_START')
    end = struct.unpack_from('<I', d, 32)[0]
    off = i + 24
    out = []
    while off + 4 <= end and off + 4 <= len(d):
        sz = struct.unpack_from('<I', d, off)[0]
        if sz < 4 or off + sz > len(d):
            break
        out.append((off, d[off + 4:off + sz]))
        off += sz
    return out
d = open(sys.argv[1], 'rb').read()
ops = ops_of(d)
lo, hi = (int(sys.argv[2]), int(sys.argv[3]))
for idx in range(lo, min(hi, len(ops))):
    off, p = ops[idx]
    print('=== op %d @%#x len %d' % (idx, off, len(p)))
    for r in range(0, len(p), 12):
        ch = p[r:r + 12]
        w = struct.unpack('<III', ch) if len(ch) == 12 else None
        print('  +%02d %s  %s' % (r, ch.hex(' '), '%#010x %#010x %#010x' % w if w else ch.hex()))
