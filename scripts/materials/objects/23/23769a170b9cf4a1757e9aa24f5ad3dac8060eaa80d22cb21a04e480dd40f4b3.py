"""按"段后1字节"分组打印段后 12 字节, 找消息终止结构"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, collections
from bound import runs, sjis, KANA
base = sys.argv[1]
d = open(os.path.join(base, 'event.enc'), 'rb').read()
cnt = struct.unpack('<I', d[0:4])[0]
G = collections.defaultdict(list)
for i in range(cnt):
    o = 16 + i * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    size = a & 2147483647
    if size < 24:
        continue
    e = d[c:c + size]
    for st, en, t in runs(e):
        if len(t) < 6:
            continue
        G[e[en] if en < len(e) else -1].append((i, st, en, t, bytes(e[en:en + 12]).hex()))
for b in sorted(G, key=lambda x: -len(G[x]))[:10]:
    L = G[b]
    print('=== 段后1字节 %02x  (%d 次) ===' % (b, len(L)))
    for i, st, en, t, post in L[:8]:
        print('  ent%-4d %s | 后:%s' % (i, t[:40], post))
    print()
