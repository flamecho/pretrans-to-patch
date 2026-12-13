"""找消息边界: 文本串 = 连续可解码单元(SJIS双字节 / [op][A1..DF]) 之后跟 00。
统计串长度与前面若干字节的关系, 找长度前缀。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
from collections import Counter
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def valid_pair(a, b):
    if LEAD(a) and (64 <= b <= 252 and b != 127):
        return 2
    return 0

def is_kana_op(a, b):
    return 161 <= b <= 241
d = open('out1/event.enc', 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
entries = []
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    entries.append(d[c:c + (a & 2147483647)])
samples = []
for e in entries:
    i = 0
    n = len(e)
    while i < n - 1:
        j = i
        chars = 0
        ok = True
        while j < n - 1:
            a, b = (e[j], e[j + 1])
            if a == 0 and b == 0:
                break
            if LEAD(a) and 64 <= b <= 252 and (b != 127):
                j += 2
                chars += 1
                continue
            if is_kana_op(a, b) and (not LEAD(a)):
                j += 2
                chars += 1
                continue
            break
        if j > i + 3 and e[j:j + 2] == b'\x00\x00':
            samples.append((i, j, j - i, chars, e))
            i = j + 2
            continue
        i += 1
print('样本数', len(samples))
for off in range(1, 13):
    hit = 0
    for s, t, L, C, e in samples[:4000]:
        if s - off >= 0:
            for cand in (L, C):
                if e[s - off] == cand:
                    hit += 1
                    break
    print('  前第%d字节 == 字节长 or 字符长 : %d/%d' % (off, hit, min(4000, len(samples))))
for s, t, L, C, e in samples[:12]:
    print('len=%2d chars=%2d 前12字节=%s | 文本=%r' % (L, C, e[max(0, s - 12):s].hex(' '), e[s:t]))
