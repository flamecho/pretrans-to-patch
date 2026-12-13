raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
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
    fs, nxt = parse(d[cur * 2048:cur * 2048 + BLK], cur + 30)
    dirs.append(fs)
    cur = nxt
allf = [(dn, f) for dn, fs in enumerate(dirs, 1) for f in fs]
print('total', len(allf))
for dn, (id_, f2, sz, cl) in allf:
    n = sz * 2048 if sz else 2048
    b = d[cl * 2048:cl * 2048 + n]
    p = b.find(b'STCM2')
    if p >= 0:
        print('dir%d id%-4d cl%-6d szcl%-4d STCM2@0x%x' % (dn, id_, cl, sz, p))
