raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)
pat = '河原'.encode('cp932')
n = 0
for ei, e in enumerate(E):
    st = 0
    while True:
        k = e.find(pat, st)
        if k < 0:
            break
        s = max(0, k - 40)
        t = min(len(e), k + 40)
        seg = e[s:t]
        print('e%-3d @%d ' % (ei, k) + seg.hex(' '))
        out = []
        i = s
        while i < t - 1:
            a, b = (seg[i - s], seg[i - s + 1])
            if (129 <= a <= 159 or 224 <= a <= 252) and 64 <= b <= 252 and (b != 127):
                try:
                    out.append(bytes([a, b]).decode('cp932'))
                    i += 2
                    continue
                except:
                    pass
            if 160 <= a <= 223:
                out.append('[%s]' % bytes([130, a]).decode('cp932'))
                i += 1
                continue
            out.append('.')
            i += 1
        print('     ->', ''.join(out))
        n += 1
        st = k + 1
        if n >= 3:
            break
    if n >= 3:
        break
print()
print('=== cd/は 出现上下文 20 例 ===')
m = 0
for i in range(1, len(ALL) - 3):
    if ALL[i] == 205:
        print('  %s [cd] %s' % (ALL[max(0, i - 7):i].hex(' '), ALL[i + 1:i + 8].hex(' ')))
        m += 1
        if m >= 20:
            break
print()
print('=== cc/の 出现上下文 12 例 ===')
m = 0
for i in range(1, len(ALL) - 3):
    if ALL[i] == 204 and ALL[i - 1] != 130:
        print('  %s [cc] %s' % (ALL[max(0, i - 7):i].hex(' '), ALL[i + 1:i + 8].hex(' ')))
        m += 1
        if m >= 12:
            break
