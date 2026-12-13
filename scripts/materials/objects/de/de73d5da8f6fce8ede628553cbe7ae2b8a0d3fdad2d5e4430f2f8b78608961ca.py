raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from collections import Counter
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)
n = len(ALL)
for b in [204, 220, 188, 172, 236, 156, 252, 140, 200, 169, 197, 180, 212, 221, 157, 237, 253]:
    c = Counter((ALL[i + 1] for i in range(n - 1) if ALL[i] == b))
    tot = sum(c.values())
    small = sum((v for k, v in c.items() if k < 128))
    nm = bytes([130, b]).decode('cp932') if 160 <= b <= 223 else '-'
    print('0x%02x(%s) n=%5d  后随<0x80比例=%.2f  top8=%s' % (b, nm, tot, small / tot, [(hex(k), v) for k, v in c.most_common(8)]))
