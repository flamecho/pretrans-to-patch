"""Re;quartz零度 SCRIPT.PAK 严格记录扫描（24 03 头）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections
d = open('_w_rq/romfs/SCRIPT.PAK', 'rb').read()
N = len(d)
recs = []
for p in range(1024, N - 6):
    if d[p - 8:p - 6] != b'$\x03':
        continue
    n = struct.unpack_from('<H', d, p)[0]
    if not 1 <= n <= 900 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    try:
        s = d[p + 2:p + 2 + 2 * n].decode('utf-16le')
    except Exception:
        continue
    if any((ord(c) < 32 or 57344 <= ord(c) <= 63743 for c in s)):
        continue
    X, Y, Z = struct.unpack_from('<3H', d, p - 6)
    recs.append((p, X, Y, Z, s))
print('records', len(recs))
pref = collections.Counter((s[0] for _, _, _, _, s in recs))
print('seqchars', sorted(pref.items())[:10], '... uniq', len(pref))
at = sum((1 for r in recs if r[4][1:2] == '@'))
print('with @name@', at)
for r in recs[:4] + recs[1000:1003]:
    print(hex(r[0]), r[1], r[2], hex(r[3]), repr(r[4][:60]))
print('--- choice probe (24 01 .. 76 17) ---')
c = 0
for p in range(1024, N - 6):
    if d[p - 14:p - 12] != b'$\x01' or d[p - 10:p - 8] != b'v\x17':
        continue
    n = struct.unpack_from('<H', d, p)[0]
    if not 1 <= n <= 900 or p + 2 + 2 * n + 2 > N:
        continue
    if d[p + 2 + 2 * n:p + 4 + 2 * n] != b'\x00\x00':
        continue
    s = d[p + 2:p + 2 + 2 * n].decode('utf-16le', 'replace')
    c += 1
    if c <= 6:
        print(hex(p), n, repr(s[:80]))
print('choice-rec', c)
