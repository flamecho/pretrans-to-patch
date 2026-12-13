raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
u = lambda d, o: struct.unpack_from('<I', d, o)[0]
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
d = open('story/SCRIPT/104.DAT', 'rb').read()
print('size', hex(len(d)))
recs = []
for p in range(0, len(d) - 16, 4):
    a, b, c, L = (u(d, p), u(d, p + 4), u(d, p + 8), u(d, p + 12))
    if a != 0 or c != 1 or L < 4 or (L > 4096) or (b != L // 4) or (p + 16 + L > len(d)):
        continue
    try:
        t = d[p + 16:p + 16 + L].decode('cp932')
    except:
        continue
    if jp.search(t):
        recs.append((p, t))
print('jp recs', len(recs))
print('first', [(hex(p), t) for p, t in recs[:6]])
print('last', [(hex(p), t) for p, t in recs[-6:]])
import collections
h = collections.Counter((p // 65536 for p, t in recs))
print(sorted(h.items())[:20])
