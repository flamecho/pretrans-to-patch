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

def dump(pat, label, lim=8, post=14, pre=6):
    print('### %s (%s)' % (label, pat.hex(' ')))
    n = 0
    for ei, e in enumerate(E):
        st = 0
        while True:
            k = e.find(pat, st)
            if k < 0:
                break
            seg = e[max(0, k - pre):k + post]
            print('  e%-3d pre=%s | %s | post=%s' % (ei, e[max(0, k - pre):k].hex(' '), pat.hex(' '), e[k + len(pat):k + post].hex(' ')))
            n += 1
            st = k + 1
            if n >= lim:
                break
        if n >= lim:
            break
    print()
dump('思'.encode('cp932'), '思')
dump('集まって'.encode('cp932'), '集まって')
dump('押し入'.encode('cp932'), '押し入')
dump(bytes([130, 231]), 'ら', lim=6)
