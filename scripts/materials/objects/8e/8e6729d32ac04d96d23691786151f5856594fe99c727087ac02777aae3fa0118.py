"""发现 kana-op: 对每个字节 X, 统计其后继落在 0xA1..0xDF 的比例。
若某 X 是"[op][kana]"的 op, 该比例应显著高于随机。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((C, sz))

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
succ = collections.defaultdict(collections.Counter)
tot = collections.Counter()
for C, sz in ents:
    d = blob[C:C + sz]
    for j in range(len(d) - 1):
        succ[d[j]][d[j + 1]] += 1
        tot[d[j]] += 1
print('%-5s %-8s %-8s %s' % ('byte', 'count', 'P(A1-DF)', 'top successors'))
rows = []
for b in range(256):
    t = tot[b]
    if t < 200:
        continue
    k = sum((v for x, v in succ[b].items() if 161 <= x <= 223))
    rows.append((k / t, t, b, succ[b].most_common(3)))
rows.sort(reverse=True)
for r, t, b, top in rows[:45]:
    print('  %02x  %-8d %.3f   %s' % (b, t, r, ' '.join(('%02x:%d' % (x, v) for x, v in top))))
