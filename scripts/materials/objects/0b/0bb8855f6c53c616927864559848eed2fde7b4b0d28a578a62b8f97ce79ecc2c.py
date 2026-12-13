"""在像素域做 16x16 tile 内的块转置穷举。"""
import numpy as np

def load(path, W=512, H=512):
    d = open(path, 'rb').read()
    b = np.frombuffer(d[len(d) - W * H // 2:], dtype=np.uint8).copy()
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p.reshape(H, W)

def tile_swap(a, bx, by):
    H, W = a.shape
    tw = th = 16
    ntx, nty = (W // tw, H // th)
    t = a.reshape(nty, th, ntx, tw)
    nyt = th // by
    nxt = tw // bx
    v = t.reshape(nty, nyt, by, nxt, nxt * 0 + nxt, bx) if False else t
    out = np.empty_like(t)
    for ty in range(nty):
        for tx in range(ntx):
            tile = t[ty, :, tx, :].reshape(nyt, by, nxt, bx)
            out[ty, :, tx, :] = tile.transpose(0, 2, 1, 3).reshape(th, tw)
    return out.reshape(H, W)

def score(a):
    H, W = a.shape
    s = 0
    c = 0
    for gy in range(0, H // 22, 3):
        for gx in range(0, W // 22, 3):
            sub = a[gy * 22:gy * 22 + 22, gx * 22:gx * 22 + 22].astype(int)
            if sub.max() < 8:
                continue
            bl = sub >= 8
            rp = bl.sum(1)
            s += rp.std() * 3 - (rp == 0).sum() * 1.5
            c += 1
    return s / max(c, 1)
if __name__ == '__main__':
    a = load('out1/FullFont0.gim')
    print('raw %.2f' % score(a))
    res = []
    for bx in (2, 4, 8, 16):
        for by in (2, 4, 8, 16):
            res.append((score(tile_swap(a, bx, by)), bx, by))
    res.sort(reverse=True)
    for r in res[:8]:
        print('  bx=%d by=%d %.2f' % r)
