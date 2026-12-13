raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('_src_hetalia/iso/PSP_GAME/USRDIR/STS.DAT', 'rb').read()
p, h = (1512732, (0, 75272, 1, 1, 0, 0, 0, 0))
import re
tobs = []
for m in re.finditer(b'tob\\x00', d):
    q = m.start()
    hd = struct.unpack('<8I', d[q:q + 32])
    if 32 < hd[1] <= len(d) - q and hd[4] < hd[1] and (hd[7] <= hd[1]):
        tobs.append((q, hd))
q, hd = [t for t in tobs if t[0] == 1512732][0]
code = d[q + 32:q + hd[4]]
N = len(code)
for stride in (2, 3, 4, 5, 6):
    best = None
    for off in range(stride):
        run = 0
        tot = 0
        i = off
        while i + stride + 1 < N:
            a = struct.unpack_from('<H', code, i)[0]
            b = struct.unpack_from('<H', code, i + stride)[0]
            tot += 1
            if b == a + 1:
                run += 1
            i += stride
        if tot and (best is None or run > best[1]):
            best = (off, run, tot)
    print('stride', stride, best)
