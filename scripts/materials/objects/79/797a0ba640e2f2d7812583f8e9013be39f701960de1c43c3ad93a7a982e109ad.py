"""区分 A0-DF 字节: 假名 vs 操作码。
思路: 若 b 是操作码, 它后面跟的是操作数(通常小值/非文本); 若是假名, 后面通常还是文本。
统计每个 b 后 '下一位仍是文本单元' 的比例。"""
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

def istext(i):
    if i + 1 < n and sjis(ALL[i], ALL[i + 1]):
        return True
    if i < n and ALL[i] in KANA:
        return True
    return False
tot = Counter()
fol = Counter()
prev = Counter()
for i in range(n):
    b = ALL[i]
    tot[b] += 1
    if i + 1 < n:
        fol[b] += 1 if istext(i + 1) else 0
print('%-6s %-6s %-8s %s' % ('byte', '总数', '后随文本%', '判定'))
rows = []
for b in range(128, 256):
    if tot[b] < 30:
        continue
    r = fol[b] / tot[b]
    rows.append((b, tot[b], r))
rows.sort(key=lambda x: x[2])
print('--- 后随文本比例最低的 30 个 (疑似操作码) ---')
for b, t, r in rows[:30]:
    print('  %02x %6d  %.3f  %s' % (b, t, r, bytes([130, b]).decode('cp932') if 160 <= b <= 223 else '-'))
print('--- 后随文本比例最高的 20 个 (确为假名) ---')
for b, t, r in rows[-20:]:
    print('  %02x %6d  %.3f  %s' % (b, t, r, bytes([130, b]).decode('cp932') if 160 <= b <= 223 else '-'))
