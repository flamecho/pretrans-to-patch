"""干净实现: 4bpp GIM 常见 swizzle = 16x16 tile, tile 内 8x8 像素块转置。
   另外尝试: 每 8x8 像素块内, 行序/列序按 log2 位翻转 (PSP GS)。"""
import numpy as np, math

def load(path, W=512, H=512):
    d = open(path, 'rb').read()
    b = np.frombuffer(d[len(d) - W * H // 2:], dtype=np.uint8).copy()
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p.reshape(H, W)

def blocks(a, BS):
    """返回 [by,bx,iy,ix] 视图副本"""
    H, W = a.shape
    return a.reshape(H // BS, BS, W // BS, BS)

def unswap(a, BS, bx, by):
    """在 BSxBS 块内, 把 (by,by) 子块坐标 (iy,ix) 与块坐标 (by,bx) 低 log2 位交换"""
    H, W = a.shape
    nby = H // BS
    nbx = W // BS
    t = a.reshape(nby, BS, nbx, BS)
    ly = int(math.log2(BS // by))
    lx = int(math.log2(BS // bx))
    out = np.empty_like(t)
    for Y in range(nby):
        for X in range(nbx):
            blk = t[Y, :, X, :]
            v = blk.reshape(BS // by, by, BS // bx, bx)
            out[Y, :, X, :] = v.transpose(0, 2, 1, 3).reshape(BS, BS)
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
            cp = bl.sum(0)
            s += rp.std() * 3 + cp.std() * 1.5 - (rp == 0).sum() * 1.5
            c += 1
    return s / max(c, 1)
if __name__ == '__main__':
    a = load('out1/FullFont0.gim')
    print('raw %.2f' % score(a))
    for BS in (8, 16, 32):
        res = []
        for by in (1, 2, 4, 8):
            for bx in (1, 2, 4, 8):
                if BS % by or BS % bx:
                    continue
                res.append((score(unswap(a, BS, bx, by)), BS, bx, by))
        res.sort(reverse=True)
        for r in res[:4]:
            print('  BS=%d bx=%d by=%d %.2f' % r)
