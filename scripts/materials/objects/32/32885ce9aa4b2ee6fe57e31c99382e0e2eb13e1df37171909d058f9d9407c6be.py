raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)

def find_str(s, pre=10, post=34):
    pat = s.encode('cp932')
    print('### %s  -> %s' % (s, pat.hex(' ')))
    n = 0
    for ei, e in enumerate(E):
        st = 0
        while True:
            k = e.find(pat, st)
            if k < 0:
                break
            print('  e%-3d @%6d 前%d:%s | %s | 后:%s' % (ei, k, pre, e[max(0, k - pre):k].hex(' '), pat.hex(' '), e[k + len(pat):k + len(pat) + post].hex(' ')))
            n += 1
            st = k + 1
            if n >= 6:
                break
        if n >= 6:
            break
    print()
for s in ['事件もなく', 'だろう', 'スーツケース', '目撃した', '持ち下さい']:
    find_str(s)
