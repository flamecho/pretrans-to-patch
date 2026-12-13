"""用 FontData.l 下标直接解字节: 打印 0..255 下标对应的 Unicode 字符。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct

def parse(path):
    d = open(path, 'rb').read()
    n = struct.unpack('<H', d[0:2])[0]
    recs = []
    off = 8
    while off + 12 <= len(d):
        recs.append(struct.unpack('<6H', d[off:off + 12]))
        off += 12
    return recs
for p in ['out1/FontData.l', 'out1/FullFontData.l', 'out1/IndDivFontData.l']:
    recs = parse(p)
    print('=== %s (n=%d) 下标 0..255 ===' % (p, len(recs)))
    s = ''.join((chr(r[0]) if r[0] < 1114112 else '?' for r in recs[:256]))
    for i in range(0, 256, 32):
        chunk = s[i:i + 32]
        print('  %3d: %s' % (i, chunk))
    print()
    print('  指定字节: ', end='')
    for b in [197, 15, 65, 148, 16, 6, 170]:
        print('%02x->%s(U+%04X) ' % (b, chr(recs[b][0]), recs[b][0]), end='')
    print()
    print()
