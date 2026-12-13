"""尝试 unit = 8 字节 (16 px) 的 swizzle"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np

def load_px(path, W=512, H=512):
    d = open(path, 'rb').read()
    b = np.frombuffer(d[len(d) - W * H // 2:], dtype=np.uint8).copy()
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p

def perm(W, H, bx, by, unitpx):
    uw = W // unitpx
    n = W * H
    dst = np.empty(n, dtype=np.int64)
    xm = bx - 1
    ym = by - 1
    for uy in range(H):
        for ux in range(uw):
            su = uy * uw + ux
            dx = ux & ~xm | uy & xm if bx > 1 else ux
            dy = uy & ~ym | ux & ym if by > 1 else uy
            if dy >= H or dx >= uw:
                return None
            du = dy * uw + dx
            dst[du * unitpx:du * unitpx + unitpx] = np.arange(su * unitpx, su * unitpx + unitpx)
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
W = H = 512
px = load_px('out1/FullFont0.gim')
for unitpx in (32, 16, 8, 64):
    res = []
    for bx in (1, 2, 4, 8, 16, 32):
        for by in (1, 2, 4, 8, 16, 32):
            p = perm(W, H, bx, by, unitpx)
            if p is None:
                continue
            res.append((score(px[p], W, H), bx, by))
    res.sort(reverse=True)
    print('unitpx=%d: %s' % (unitpx, ['bx=%d by=%d %.2f' % (b, a, s) for s, a, b in res[:4]]))
