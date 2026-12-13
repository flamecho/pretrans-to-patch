"""检查高频码 108/34/124 的真实上下文, 看是否来自某种固定记录结构。"""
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
TARGET = {108, 34, 124, 0, 1, 130}
print('=== 目标字节的原始上下文 (hex) ===')
for k, C, sz in ents[:6]:
    d = blob[C:C + sz]
    for j in range(0, min(len(d), 400)):
        if d[j] in (108, 124):
            lo = max(0, j - 8)
            hi = min(len(d), j + 9)
            mark = ''.join(('*' if lo + i == j else ' ' for i in range(hi - lo)))
            hexs = ' '.join(('%02x' % x for x in d[lo:hi]))
            print('e%-3d @%-5d %s  %s' % (k, j, hexs, mark))
    print('---')
print()
print('=== 108 的后继是 34 的比例 ===')
for off, sz in [(C, s) for kk, C, s in ents]:
    pass
d = blob
c108 = c34 = c124 = 0
prev = None
seq2 = collections.Counter()
for kk, C, sz in ents:
    dd = blob[C:C + sz]
    for j in range(1, len(dd)):
        a, b = (dd[j - 1], dd[j])
        if a == 108:
            seq2['108', b] += 1
print('108 后继 top:', collections.Counter((blob[j + 1] for j in range(len(blob) - 1) if blob[j] == 108)).most_common(6))
print('124 后继 top:', collections.Counter((blob[j + 1] for j in range(len(blob) - 1) if blob[j] == 124)).most_common(6))
print('34  后继 top:', collections.Counter((blob[j + 1] for j in range(len(blob) - 1) if blob[j] == 34)).most_common(6))
