raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
d = open('PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR', 'rb').read()
BLK = 61440

def parse(buf, base):
    out = []
    off = 0
    while off + 6 <= len(buf):
        i, f2, sz = struct.unpack_from('<HHH', buf, off)
        if f2 == 0:
            break
        out.append((i, f2, sz, base))
        base += sz if sz else f2
        off += 6
    return (out, base)
cur = 0
dirs = []
for n in range(9):
    buf = d[cur * 2048:cur * 2048 + BLK]
    fs, nxt = parse(buf, cur + 30)
    dirs.append((cur, fs))
    cur = nxt
for dn, (c, fs) in enumerate(dirs, 1):
    print('dir%d files=%d clusters=%d' % (dn, len(fs), sum((f[2] for f in fs))))
d3 = dirs[2][1]
print('--- dir3 first 8 ---')
for i, (id_, f2, sz, cl) in enumerate(d3[:8]):
    print(i, 'id', id_, 'f2', f2, 'szcl', sz, 'cl', cl, 'bytes', (z := d[cl * 2048:cl * 2048 + 96].hex(' ')))
