"""うみねこ main.snr：`03 <u16 len> <cp932 text> 00` 记录扫描 + 分类统计"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
d = open('_w_um/rom/main.snr', 'rb').read()
N = len(d)
recs = []
p = 0
while p < N - 4:
    if d[p] != 3:
        p += 1
        continue
    L = struct.unpack_from('<H', d, p + 1)[0]
    if not 2 <= L <= 6000 or p + 3 + L > N:
        p += 1
        continue
    if d[p + 3 + L - 1] != 0:
        p += 1
        continue
    try:
        t = d[p + 3:p + 3 + L - 1].decode('cp932')
    except Exception:
        p += 1
        continue
    if any((ord(c) < 32 for c in t)):
        p += 1
        continue
    jp = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    if jp * 2 < len(t):
        p += 1
        continue
    recs.append((p, L, t))
    p += 3 + L
print('recs', len(recs), 'chars', sum((len(t) for _, _, t in recs)))
print('len buckets', collections.Counter(('L' if len(t) > 60 else 'M' if len(t) > 20 else 'S' for _, _, t in recs)))
vo = [r for r in recs if '@v' in r[2]]
qu = [r for r in recs if '「' in r[2]]
print('with @v', len(vo), 'with 「', len(qu))
for r in recs[:3]:
    print(hex(r[0]), r[1], repr(r[2][:50]))
print('--- sample @v ---')
for r in vo[:3]:
    print(hex(r[0]), repr(r[2][:90]))
