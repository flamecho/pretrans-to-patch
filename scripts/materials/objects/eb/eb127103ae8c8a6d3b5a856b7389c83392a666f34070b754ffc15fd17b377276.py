raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np

def load_px(path, W=512, H=512):
    d = open(path, 'rb').read()
    b = np.frombuffer(d[len(d) - W * H // 2:], dtype=np.uint8).copy()
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p

def perm(W, H, bx, by):
    uw = W // 32
    n = W * H
    dst = np.empty(n, dtype=np.int64)
    xm = bx - 1
    ym = by - 1
    for uy in range(H):
        for ux in range(uw):
            su = uy * uw + ux
            dx = ux & ~xm | uy & xm
            dy = uy & ~ym | ux & ym
            if dy >= H or dx >= uw:
                return None
            du = dy * uw + dx
            dst[du * 32:du * 32 + 32] = np.arange(su * 32, su * 32 + 32)
    return dst

def score(a, W, H):
    a = a.reshape(H, W)
    s = 0
    c = 0
    for gy in range(0, H // 22, 3):
        for gx in range(0, W // 22, 3):
            sub = a[gy * 22:gy * 22 + 22, gx * 22:gx * 22 + 22].astype(int)
            if sub.max() < 8:
                continue
            rp = (sub >= 8).sum(1)
            s += rp.std() * 3 - (rp == 0).sum() * 1.5
            c += 1
    return s / max(c, 1)
d = open('out1/FullFont0.gim', 'rb').read()
b = np.frombuffer(d[len(d) - 131072:], dtype=np.uint8).copy()
W = H = 512
px = load_px('out1/FullFont0.gim')
print('raw %.2f' % score(px, W, H))
res = []
for bx in (1, 2, 4, 8, 16, 32):
    for by in (1, 2, 4, 8, 16, 32):
        p = perm(W, H, bx, by)
        if p is None:
            continue
        res.append((score(px[p], W, H), bx, by))
res.sort(reverse=True)
for sc, bx, by in res[:8]:
    print('  bx=%d by=%d %.2f' % (bx, by, sc))
