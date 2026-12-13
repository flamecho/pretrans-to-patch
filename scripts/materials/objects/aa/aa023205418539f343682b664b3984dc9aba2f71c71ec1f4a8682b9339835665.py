raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])

def show(pat, label, pre=14, post=8, limit=14):
    print('### 模式 %s (%s)' % (label, pat.hex(' ')))
    n = 0
    for ei, e in enumerate(E):
        st = 0
        while True:
            k = e.find(pat, st)
            if k < 0:
                break
            print('  e%-3d @%5d 前%d: %-42s | %s | 后: %s' % (ei, k, pre, e[max(0, k - pre):k].hex(' '), pat.hex(' '), e[k + len(pat):k + len(pat) + post].hex(' ')))
            n += 1
            st = k + 1
            if n >= limit:
                break
        if n >= limit:
            break
    print()
show(bytes([129, 64, 130, 162, 0]), '\u3000い NUL')
show(bytes([130, 162, 130, 162, 130, 166]), 'いいえ')
show(bytes([205, 129, 64, 130, 162]), 'は\u3000い(candidate)')
show(bytes([130, 205, 129, 64]), 'は+space(2byte)')
