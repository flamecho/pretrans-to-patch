"""Re;quartz零度 SCRIPT.PAK 记录形状探针（≤80 行）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
d = open('_w_rq/romfs/SCRIPT.PAK', 'rb').read()
N = len(d)

def isjp(v):
    return 12353 <= v <= 12543 or 19968 <= v <= 40959 or 12288 <= v <= 12351 or (65281 <= v <= 65376) or (8208 <= v <= 8240) or (v in (32, 33, 63))
runs = []
i = 17540
start = None
cnt = 0
while i < N - 1:
    v = struct.unpack_from('<H', d, i)[0]
    if isjp(v):
        if start is None:
            start = i
        cnt += 1
    else:
        if start is not None and cnt >= 8:
            runs.append((start, cnt))
        start = None
        cnt = 0
    i += 2
print('runs', len(runs))
for s, c in runs[:6]:
    print('---', hex(s), 'len', c)
    print('  before:', d[s - 16:s].hex(' '))
    print('  text  :', d[s:s + min(2 * c, 60)].decode('utf-16le', 'replace'))
print('total chars', sum((c for _, c in runs)))
