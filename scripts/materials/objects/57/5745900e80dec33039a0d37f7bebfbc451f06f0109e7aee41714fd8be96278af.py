"""假设: 文本串前有 u16 big-endian 长度。扫描所有 00 XX 后紧跟 SJIS 首字节的位置,
测量其后连续文本单元长度, 与 XX 比较。"""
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
res = []
i = 0
while i < n - 2:
    if ALL[i] == 0 and 1 <= ALL[i + 1] <= 127 and LEAD(ALL[i + 2]):
        L = ALL[i] << 8 | ALL[i + 1]
        j = i + 2
        units = 0
        s = ''
        while j < n - 1:
            ch = sjis(ALL[j], ALL[j + 1])
            if ch:
                s += ch
                j += 2
                units += 1
                continue
            if ALL[j] in KANA:
                try:
                    k = bytes([130, ALL[j]]).decode('cp932')
                    s += k
                    j += 1
                    units += 1
                    continue
                except:
                    pass
            break
        res.append((L, j - (i + 2), units, s))
        i = j
    i += 1
print('候选数', len(res))
hit = sum((1 for L, bl, ul, s in res if L == bl))
print('declared == 实际字节长 :', hit)
hit2 = sum((1 for L, bl, ul, s in res if L == ul))
print('declared == 字符数     :', hit2)
diff = Counter((L - bl for L, bl, ul, s in res))
print('L-字节长 分布 top10:', diff.most_common(10))
diff2 = Counter((L - ul for L, bl, ul, s in res))
print('L-字符数 分布 top10:', diff2.most_common(10))
print()
for L, bl, ul, s in res[:25]:
    print('  L=%3d bytes=%3d chars=%3d | %s' % (L, bl, ul, s))
