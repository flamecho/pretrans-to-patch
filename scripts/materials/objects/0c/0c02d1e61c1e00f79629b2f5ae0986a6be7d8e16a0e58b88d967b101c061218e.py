"""字典代换解码 + 逐 token 日志，用于定位失步点。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
d = open('PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR', 'rb').read()
fs = int(sys.argv[1], 16) if len(sys.argv) > 1 else 4052992
maxout = int(sys.argv[2], 16) if len(sys.argv) > 2 else 2048
pre = d[fs:fs + 512]
out = bytearray()
log = []
p = fs + 512
while len(out) < maxout:
    fp = p
    fl = d[p]
    p += 1
    for t in range(8):
        if fl >> t & 1:
            i = d[p]
            p += 1
            s = pre[2 * i:2 * i + 2]
            log.append((len(out), fp, t, 'D', i, s))
            out += s
        else:
            b = d[p]
            p += 1
            log.append((len(out), fp, t, 'L', b, bytes([b])))
            out.append(b)
open('out_dbg.bin', 'wb').write(out)
print(repr(out[:64]))
import re
txt = out.decode('cp932', 'replace')
i = txt.find('#Name[2]')
print('Name[2] @', i)
for j in range(max(0, i - 20), min(len(txt), i + 60)):
    pass
print(txt[i - 10:i + 50] if i > 0 else txt[:80])
for e in log:
    if 336 <= e[0] <= 464:
        print('out %#05x flag@%#x t%d %s %#04x %r' % (e[0], e[1], e[2], e[3], e[4], e[5]))
