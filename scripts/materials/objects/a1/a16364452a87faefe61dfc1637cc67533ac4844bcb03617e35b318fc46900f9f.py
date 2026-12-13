"""找文本串起始处的前导字节: 统计所有 >=4 字符文本段前面 1~3 字节的分布"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from collections import Counter
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
KANA = set(range(160, 224))

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        return bytes([a, b]).decode('cp932')
    except:
        return None
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
E = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    E.append(d[c:c + (a & 2147483647)])
ALL = b''.join(E)
n = len(ALL)
segs = []
i = 0
while i < n - 1:
    ch = sjis(ALL[i], ALL[i + 1])
    if ch:
        j = i
        s = [ch]
        while j < n - 1:
            j += 2 if True else 0
            if j >= n - 1:
                break
            c2 = sjis(ALL[j], ALL[j + 1])
            if c2:
                s.append(c2)
                continue
            if ALL[j] in KANA:
                try:
                    s.append(bytes([130, ALL[j]]).decode('cp932'))
                    j += 1
                    continue
                except:
                    pass
            break
        if len(s) >= 4:
            segs.append((i, j, ''.join(s)))
        i = j
    elif ALL[i] in KANA:
        try:
            k = bytes([130, ALL[i]]).decode('cp932')
            j = i
            s = [k]
            while j < n - 1:
                j += 1
                c2 = sjis(ALL[j], ALL[j + 1]) if j + 1 < n else None
                if c2:
                    s.append(c2)
                    j += 1
                    continue
                if ALL[j] in KANA:
                    try:
                        s.append(bytes([130, ALL[j]]).decode('cp932'))
                        continue
                    except:
                        pass
                break
            if len(s) >= 4:
                segs.append((i, j, ''.join(s)))
            i = j
            continue
        except:
            pass
        i += 1
    else:
        i += 1
print('文本段(>=4)数:', len(segs))
for k in (1, 2, 3):
    c = Counter()
    for s, t, txt in segs:
        if s - k >= 0:
            c[ALL[s - k]] += 1
    print(' 前%d字节 top15:' % k, [(hex(a), b) for a, b in c.most_common(15)])
c = Counter()
for s, t, txt in segs:
    if s - 2 >= 0:
        c[ALL[s - 2], ALL[s - 1]] += 1
print(' 前2字节组合 top15:', [('%02x %02x' % (a, b), v) for (a, b), v in c.most_common(15)])
c = Counter()
for s, t, txt in segs:
    if t < n:
        c[ALL[t]] += 1
print(' 段后第1字节 top20:', [(hex(a), b) for a, b in c.most_common(20)])
print()
for s, t, txt in segs[:20]:
    print('  [%s] %s  |后:%s' % (ALL[max(0, s - 6):s].hex(' '), txt, ALL[t:t + 6].hex(' ')))
