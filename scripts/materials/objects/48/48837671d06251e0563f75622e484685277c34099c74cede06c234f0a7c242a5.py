"""检验: 6c/7c/4c/5c/2c/3c 是否为 2 字节指令头 (op + operand)。
以及是否存在 "op u16" 的固定结构。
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
print('e1 长度', len(d))
print('\n所有 "ec 01" 位置及前 3 字节:')
for j in range(len(d) - 1):
    if d[j] == 236 and d[j + 1] == 1:
        lo = max(0, j - 3)
        print('  @%-5d ... %s' % (j, ' '.join(('%02x' % x for x in d[lo:j + 3]))))
print('\n=== ?c 码的 2 字节后继分布 (后继2字节) ===')
fam = [28, 44, 60, 76, 92, 108, 124, 140, 156, 172, 188, 204, 220, 236, 252]
c2 = collections.Counter()
c3 = collections.Counter()
for kk, C, sz in ents:
    dd = blob[C:C + sz]
    for j in range(len(dd) - 2):
        if dd[j] in fam:
            c2[dd[j], dd[j + 1]] += 1
            c3[dd[j], dd[j + 1], dd[j + 2]] += 1
for op in fam:
    top = collections.Counter({v: c for (o, v), c in c2.items() if o == op}).most_common(5)
    tot = sum((c for (o, v), c in c2.items() if o == op))
    print('  %02x tot=%-6d top1=%s' % (op, tot, ['%02x:%d' % (v, c) for v, c in top][:4]))
print()
for op in (108, 124, 76, 92):
    t3 = collections.Counter({b: c for (o, a, b), c in c3.items() if o == op}).most_common(6)
    print('  %02x 后继2-B: %s' % (op, ['%02x:%d' % (b, c) for b, c in t3]))
