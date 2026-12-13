raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np, sys

def tbl(wu, hu, bx, by):
    import math
    lx = int(math.log2(bx))
    ly = int(math.log2(by))
    m = []
    for uy in range(hu):
        r = []
        for ux in range(wu):
            nx = ux & ~((1 << lx) - 1) | uy & (1 << lx) - 1
            ny = uy & ~((1 << ly) - 1) | ux & (1 << ly) - 1
            r.append((ny, nx))
        m.append(r)
    return m
d = open(sys.argv[1], 'rb').read()
W, H = (1024, 128)
src = np.frombuffer(d[len(d) - W * H:], dtype=np.uint8)
wu = W // 16
T = tbl(wu, H, 4, 8)
out = np.zeros_like(src)
for uy in range(H):
    for ux in range(wu):
        s = (uy * wu + ux) * 16
        ny, nx = T[uy][ux]
        out[(ny * wu + nx) * 16:(ny * wu + nx) * 16 + 16] = src[s:s + 16]
out = out.reshape(H, W)
for g in [0, 1, 2, 3, 4, 5]:
    gx = g % 64 * 16
    gy = g // 64 * 16
    print('--- g%d ---' % g)
    for y in range(16):
        print(''.join(('#' if out[gy + y, gx + x] > 160 else '+' if out[gy + y, gx + x] > 64 else '.' if out[gy + y, gx + x] > 16 else ' ' for x in range(16))))
