"""Re;quartz零度：$N/$n/$b 样本 + 选项候选"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, re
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
    s = d[p + 2:p + 2 + 2 * n].decode('utf-16le', 'replace')
    if '�' in s:
        continue
    recs.append((p, s))
print('recs', len(recs))
for cmd in ('$N', '$n', '$b', '$['):
    ex = [r for r in recs if cmd in r[1]][:3]
    print('==', cmd)
    for p, s in ex:
        i = s.index(cmd)
        print('  ', hex(p), repr(s[max(0, i - 20):i + 30]))
print('== 短记录（<=12字）前20 ==')
short = [(p, s) for p, s in recs if len(s) <= 12]
print('count', len(short))
for p, s in short[:20]:
    print('  ', hex(p), repr(s))
