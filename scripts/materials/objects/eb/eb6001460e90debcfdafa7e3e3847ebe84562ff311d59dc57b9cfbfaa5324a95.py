"""用 tutorial.dat (78% 明文, 结构已知) 当 ground truth, 验证:
   Q1) 假名到底是 0x82 0x9F..0xF1 (标准 cp932) 还是 0x82 0x40..0x91
   Q2) 是否存在"单字节假名"(省略 0x82)
   Q3) 单字节 [op][B] 插入假名 是否存在
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
d = open('out1/event/tutorial.dat', 'rb').read()
import struct
cnt = struct.unpack('<I', d[:4])[0]
offs = list(struct.unpack('<%dI' % cnt, d[4:4 + cnt * 4]))
print('count', cnt, 'first off', hex(offs[0]))
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
i = 0
n = len(d)
pair = collections.Counter()
solo = collections.Counter()
tot2 = 0
while i < n - 1:
    a, b = (d[i], d[i + 1])
    if LEAD(a) and 64 <= b <= 252 and (b != 127):
        try:
            c = bytes([a, b]).decode('cp932')
        except Exception:
            c = None
        if c:
            if a == 130:
                pair[b] += 1
            tot2 += 1
            i += 2
            continue
    if 160 <= a <= 223:
        solo[a] += 1
    i += 1
print('\nQ1) 0x82 后面的字节分布 (前 40):')
for b, c in pair.most_common(40):
    print('   82 %02x -> %-3s  x%d' % (b, bytes([130, b]).decode('cp932', 'replace'), c))
inR2 = sum((c for b, c in pair.items() if 64 <= b <= 145))
print('   落在"R2 区间"(40..91) 的: %d / %d = %.2f%%' % (inR2, sum(pair.values()), 100.0 * inR2 / sum(pair.values())))
print('   落在标准假名区(9F..F1) 的: %d' % sum((c for b, c in pair.items() if 159 <= b <= 241)))
print('\nQ2) 单独出现的 A0..DF 字节 (前 30):')
for b, c in solo.most_common(30):
    print('   %02x (=82%02x -> %s)  x%d' % (b, b, bytes([130, b]).decode('cp932', 'replace'), c))
print('   合计 %d 次' % sum(solo.values()))
