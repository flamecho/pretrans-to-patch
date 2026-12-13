raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from collections import Counter
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        return bytes([a, b]).decode('cp932')
    except:
        return None
KANA = set(range(160, 224))
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)
n = len(ALL)
start = [False] * n
for i in range(n - 1):
    if sjis(ALL[i], ALL[i + 1]) or ALL[i] in KANA:
        start[i] = True
res = []
for b in range(160, 224):
    idx = [i for i in range(n) if ALL[i] == b]
    if len(idx) < 40:
        continue
    m = len(idx)
    nxt = sum((1 for i in idx if i + 1 < n and start[i + 1]))
    prv = sum((1 for i in idx if i >= 1 and start[i - 1] or True))
    both = sum((1 for i in idx if i + 1 < n and i >= 1 and start[i + 1] and (ALL[i - 1] in KANA or sjis(ALL[i - 1], ALL[i]) if i >= 1 else False)))
    small = sum((1 for i in idx if i + 1 < n and ALL[i + 1] < 16))
    res.append((b, m, nxt / m, small / m))
res.sort(key=lambda x: x[2])
print('%-5s %-6s %-7s %-7s %s' % ('byte', '总数', '后随文本', '后随<0x10', '对应假名'))
for b, m, r, s in res:
    print('  %02x  %6d  %.3f   %.3f    %s' % (b, m, r, s, bytes([130, b]).decode('cp932')))
