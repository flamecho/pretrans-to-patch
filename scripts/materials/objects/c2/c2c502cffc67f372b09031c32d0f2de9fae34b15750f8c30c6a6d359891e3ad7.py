"""うみねこ main.snr 记录形状探针：cp932 长串 + 前置字节"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('_w_um/rom/main.snr', 'rb').read()
N = len(d)
res = []
i = 0
while i < N - 8:
    if d[i] == 0:
        i += 1
        continue
    j = d.find(b'\x00', i)
    if j < 0 or j - i < 12 or j - i > 4000:
        i = j + 1 if j > 0 else N
        continue
    s = d[i:j]
    try:
        t = s.decode('cp932')
    except Exception:
        i = j + 1
        continue
    jp = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    if jp >= 6:
        res.append((i, j, t))
    i = j + 1
print('candidate strings', len(res), 'total chars', sum((len(t) for _, _, t in res)))
for i, j, t in res[:5]:
    print(hex(i), j - i, repr(d[i - 12:i].hex(' ')), repr(t[:40]))
print('--- last ---')
for i, j, t in res[-3:]:
    print(hex(i), j - i, repr(t[:40]))
