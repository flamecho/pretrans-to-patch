"""Re;quartz零度：含控制符的记录 / $ 命令分布 / 选项线索"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, re
d = open('_w_rq/romfs/SCRIPT.PAK', 'rb').read()
N = len(d)
ctrl = collections.Counter()
dollar = collections.Counter()
ndollar = 0
optlike = []
ok = 0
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
    ok += 1
    for c in s:
        if ord(c) < 32:
            ctrl[hex(ord(c))] += 1
    for m in re.finditer('\\$([A-Za-z\\[]?)', s):
        dollar[m.group(1)] += 1
    if '$d' in s:
        ndollar += 1
        if len(optlike) < 6:
            optlike.append((hex(p), s[:120]))
print('ok records', ok)
print('ctrl', ctrl.most_common(8))
print('dollar cmds', dollar.most_common(12))
print('$d records', ndollar)
for p, s in optlike:
    print(p, repr(s))
