raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
print('count', cnt, 'hdr', d[0:16].hex(' '))
tbl = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    tbl.append((a & 2147483647, b, c))
print('前 6 条:', [(hex(a), b, c) for a, b, c in tbl[:6]])
big = sorted(range(cnt), key=lambda i: -tbl[i][0])[:6]
for i in big:
    a, b, c = tbl[i]
    print('--- entry %d size=%d off=0x%X size2=%d ---' % (i, a, c, b))
    e = d[c:c + a]
    print(e[:256].hex(' '))
    print(repr(e[:256]))
