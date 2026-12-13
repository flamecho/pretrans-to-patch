raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from collections import Counter
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def sjis(a, b):
    if not LEAD(a):
        return False
    if not (64 <= b <= 252 and b != 127):
        return False
    try:
        bytes([a, b]).decode('cp932')
        return True
    except:
        return False
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
out = []
for ei, e in enumerate(E):
    i = 0
    n = len(e)
    while i < n - 2:
        if sjis(e[i], e[i + 1]):
            j = i
            s = ''
            while j < n - 1 and sjis(e[j], e[j + 1]):
                s += bytes([e[j], e[j + 1]]).decode('cp932')
                j += 2
            if len(s) >= 2 and j < n and (e[j] == 0):
                out.append((ei, i, j, s, e))
                i = j + 1
                continue
        i += 1
print('纯SJIS串数:', len(out))
c1 = Counter()
c2 = Counter()
c3 = Counter()
c4 = Counter()
for ei, s, t, txt, e in out:
    for k, cc in ((1, c1), (2, c2), (3, c3), (4, c4)):
        if s - k >= 0:
            cc[e[s - k]] += 1
for nm, cc in (('前1', c1), ('前2', c2), ('前3', c3), ('前4', c4)):
    print(nm, 'top12:', [(hex(k), v) for k, v in cc.most_common(12)])
print()
for ei, s, t, txt, e in out[:45]:
    print('e%-4d [%s] | %s' % (ei, e[max(0, s - 8):s].hex(' '), txt))
