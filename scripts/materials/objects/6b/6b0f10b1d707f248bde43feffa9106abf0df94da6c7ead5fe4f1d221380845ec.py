"""在 unitpx=8,bx=by=8 基础上, 再搜索 tile 内的行/列重排 (bit-reverse, interleave)。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import numpy as np

def load_px(path, W=512, H=512):
    d = open(path, 'rb').read()
    b = np.frombuffer(d[len(d) - W * H // 2:], dtype=np.uint8).copy()
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p

def base_perm(W, H, bx, by, unitpx):
    uw = W // unitpx
    dst = np.empty(W * H, dtype=np.int64)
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
            cp = (sub >= 8).sum(0)
            s += rp.std() * 3 + cp.std() * 2 - (rp == 0).sum() * 1.5 - (cp == 0).sum() * 0.5
            c += 1
    return s / max(c, 1)

def bitrev3(x):
    return int('{:03b}'.format(x)[::-1], 2)
W = H = 512
px = load_px('out1/FullFont0.gim')
p = base_perm(W, H, 8, 8, 8)
a = px[p].reshape(H, W)
print('base(unitpx8,8x8) %.2f' % score(a, W, H))
import itertools
cands = {'id': list(range(8)), 'bitrev': [bitrev3(i) for i in range(8)], 'swap01': [1, 0, 3, 2, 5, 4, 7, 6], 'rot4': [4, 5, 6, 7, 0, 1, 2, 3], 'rev': list(range(7, -1, -1))}
for name, perm in cands.items():
    b = a.copy()
    for ty in range(0, H, 8):
        blk = a[ty:ty + 8]
        b[ty:ty + 8] = blk[perm]
    print('  row %s %.2f' % (name, score(b, W, H)))
