"""Re;quartz零度 SCRIPT.PAK 记录详情：头字段 + 串形态"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('_w_rq/romfs/SCRIPT.PAK', 'rb').read()
N = len(d)
shown = 0
for p in range(1024, N - 6):
    n = struct.unpack_from('<H', d, p)[0]
    if not 1 <= n <= 600 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    raw = d[p:p + 2 * n]
    try:
        s = raw.decode('utf-16le')
    except Exception:
        continue
    if any((ord(c) < 32 or 57344 <= ord(c) <= 63743 for c in s)):
        continue
    hdr = struct.unpack_from('<8H', d, p - 16)
    print(hex(p), 'hdr', [hex(x) for x in hdr], 'n', n)
    print('   ', repr(s[:70]), '| tail', repr(s[-6:]))
    shown += 1
    if shown >= 10:
        break
print('--- tail bytes after some records ---')
for p in (17992, 18058):
    n = struct.unpack_from('<H', d, p)[0]
    e = p + 2 + 2 * n
    print(hex(p), d[e:e + 16].hex(' '))
