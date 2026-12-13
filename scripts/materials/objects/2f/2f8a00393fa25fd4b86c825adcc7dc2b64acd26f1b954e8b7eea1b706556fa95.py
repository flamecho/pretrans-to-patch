"""Re;quartz零度：所有 (n,text,00 00) 记录的 p-8 前缀直方图"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
d = open('_w_rq/romfs/SCRIPT.PAK', 'rb').read()
N = len(d)
hist = collections.Counter()
samp = {}
for p in range(1024, N - 6):
    n = struct.unpack_from('<H', d, p)[0]
    if not 1 <= n <= 900 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    s = d[p + 2:p + 2 + 2 * n].decode('utf-16le', 'replace')
    if '�' in s or any((ord(c) < 32 for c in s)):
        continue
    pre = d[p - 8:p - 6].hex()
    hist[pre] += 1
    if pre in ('2403',):
        continue
    samp.setdefault(pre, (p, s[:50]))
print('prefixes', len(hist))
for pre, c in hist.most_common(12):
    p, s = samp.get(pre, (0, ''))
    print(pre, c, hex(p), repr(s))
