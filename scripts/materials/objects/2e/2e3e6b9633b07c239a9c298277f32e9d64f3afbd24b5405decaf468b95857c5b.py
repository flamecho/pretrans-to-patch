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

def find(pat, label, lim=10, pre=10, post=12):
    print('### %s = %s' % (label, pat.hex(' ')))
    n = 0
    for ei, e in enumerate(E):
        st = 0
        while True:
            k = e.find(pat, st)
            if k < 0:
                break
            print('  e%-3d %s | %s | %s' % (ei, e[max(0, k - pre):k].hex(' '), pat.hex(' '), e[k + len(pat):k + post].hex(' ')))
            n += 1
            st = k + 1
            if n >= lim:
                break
        if n >= lim:
            break
    print('  总命中:', sum((e.find(pat) != -1 for e in E)))
    print()
find('思われる'.encode('cp932'), '思われる(全SJIS)')
find('思われ'.encode('cp932'), '思われ(全SJIS)')
find(bytes([100, 3, 3]), '64 03 03', lim=12)
find(bytes([124, 30, 1]), '7c 1e 01', lim=12)
print('### 统计: 文本段结束后紧跟的 3 字节模式 (在长段之后)')
