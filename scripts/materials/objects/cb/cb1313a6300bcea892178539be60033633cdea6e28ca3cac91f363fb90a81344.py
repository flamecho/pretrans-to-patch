"""Re;quartz零度 SCRIPT.PAK 记录扫描：opcode 直方图 + 样本"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, sys
d = open('_w_rq/romfs/SCRIPT.PAK', 'rb').read()
N = len(d)
hist = collections.Counter()
samples = {}
cnt = 0
for p in range(1024, N - 6):
    n = struct.unpack_from('<H', d, p)[0]
    if not 1 <= n <= 600 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    try:
        s = d[p:p + 2 * n].decode('utf-16le')
    except Exception:
        continue
    bad = any((ord(c) < 32 or 57344 <= ord(c) <= 63743 for c in s))
    if bad:
        continue
    if p < 10:
        continue
    op = d[p - 10:p - 8]
    hist[op.hex()] += 1
    cnt += 1
    samples.setdefault(op.hex(), (p, s[:40]))
print('total records', cnt)
for op, c in hist.most_common(10):
    p, s = samples[op]
    print(op, c, hex(p), repr(s))
