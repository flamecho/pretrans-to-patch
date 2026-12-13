"""4bpp 16x16 tile 字节重排穷举: 每个 tile = 128 字节 (16x16x0.5).
   在 tile 内按 (bx,by) 做块交换 + 逐块内字节序交换, 穷举。"""
import numpy as np, math, itertools

def load(path):
    d = open(path, 'rb').read()
    return np.frombuffer(d[len(d) - 131072:], dtype=np.uint8).copy()

def swz(b, W, H, bx, by, byte_swap=False):
    """以 16x16 像素 tile 为单位 (128 字节), tile 内部块交换。"""
    tw, th = (16, 16)
    ntx, nty = (W // tw, H // th)
    t = b.reshape(nty, tw // 2, ntx, th, 2).transpose(0, 2, 3, 1, 4)
    t = b.reshape(nty, ntx, th, tw // 2, 2)
    out = np.zeros_like(t)
    lx = int(math.log2(bx))
    ly = int(math.log2(by))
    for ty in range(nty):
        for tx in range(ntx):
            tile = t[ty, tx].reshape(th, tw // 2, 2)
            bxb = bx // 2
            ny2 = th // by
            nx2 = tw // 2 // bxb
            v = tile.reshape(ny2, by, nx2, bxb, 2).transpose(0, 2, 1, 3, 4).reshape(th, tw // 2, 2)
            out[ty, tx] = v
    return out.transpose(0, 2, 1, 3).reshape(-1).reshape(nty * ntx * th * tw // 2, 2).reshape(-1)

def score_px(a):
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

def to_px(b, W, H):
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p.reshape(H, W)
if __name__ == '__main__':
    b = load('out1/FullFont0.gim')
    print('raw %.2f' % score_px(to_px(b, 512, 512)))
    res = []
    for bx in (2, 4, 8, 16):
        for by in (2, 4, 8, 16):
            s = swz(b, 512, 512, bx, by)
            res.append((score_px(to_px(s, 512, 512)), bx, by))
    res.sort(reverse=True)
    for r in res[:8]:
        print('  bx=%d by=%d %.2f' % r)
