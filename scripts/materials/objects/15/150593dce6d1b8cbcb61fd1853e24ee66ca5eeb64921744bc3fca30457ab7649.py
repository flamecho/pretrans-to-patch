"""尝试多种指令长度假设, 看哪个能让操作数呈现"小整数/序号递增"特征。
假设:
 H1: 2B  [op][arg]
 H2: 3B  [op][u16 LE]
 H3: 3B  [u16][op]
 H4: 4B  [?c][arg][ec/ed][01]  (即 [op][arg] 后跟常量 ec01)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))
d = blob[ents[1][1]:ents[1][1] + ents[1][2]]
print('@316 起按 4B 分组:')
for j in range(320, 348, 4):
    g = d[j:j + 4]
    print('  @%-5d %s   -> op=%02x arg=%02x tr=%s u16le=%d' % (j, ' '.join(('%02x' % b for b in g)), g[0], g[1], ' '.join(('%02x' % b for b in g[2:])), struct.unpack('<H', g[2:4])[0]))
print()
print('统计 [?c][arg][ec|ed][01] 结构:')
import re
cnt = collections.Counter()
fam = set([28, 44, 60, 76, 92, 108, 124, 140, 156, 172, 188, 204, 220, 236, 252])
for kk, C, sz in ents:
    dd = blob[C:C + sz]
    for j in range(len(dd) - 3):
        if dd[j] in fam and dd[j + 2] in (236, 237) and (dd[j + 3] == 1):
            cnt[dd[j]] += 1
print('  命中:', dict(cnt))
print()
tot = collections.Counter()
for kk, C, sz in ents:
    dd = blob[C:C + sz]
    for j in range(len(dd) - 3):
        if dd[j] in fam:
            tot[dd[j]] += 1
for op, c in cnt.most_common():
    print('  %02x: %d / %d = %.1f%%' % (op, c, tot[op], 100 * c / tot[op]))
