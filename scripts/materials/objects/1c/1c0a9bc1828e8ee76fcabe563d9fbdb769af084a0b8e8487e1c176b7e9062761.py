"""GIM 4bpp/8bpp atlas swizzle: 以像素块 (bx,by) 做转置式重排。"""
import numpy as np, sys, struct

def load_px(path, W, H, bpp):
    d = open(path, 'rb').read()
    n = W * H * bpp // 8
    b = np.frombuffer(d[len(d) - n:], dtype=np.uint8).copy()
    if bpp == 4:
        px = np.empty(W * H, dtype=np.uint8)
        px[0::2] = b >> 4 & 15
        px[1::2] = b & 15
        return px.reshape(H, W)
    return b[:W * H].reshape(H, W)

def swap_tiles(a, bx, by):
    """把 atlas 视为 (H/by, by, W/bx, bx) 的块, 转置外层与内层组合:
       目标: out[Y,X] = a[y,x] with 块坐标 (bx,by) 的低位交换 """
    H, W = a.shape
    ny = H // by
    nx = W // bx
    t = a.reshape(ny, by, nx, bx)
    t = t.transpose(0, 2, 1, 3)
    return t.reshape(H, W)

def score(a):
    """用字形边界的"行投影稀疏性"打分: 正确时应大部分行在字形上部集中"""
    H, W = a.shape
    s = 0.0
    c = 0
    for gy in range(0, H // 22, 2):
        for gx in range(0, W // 22, 3):
            sub = a[gy * 22:gy * 22 + 22, gx * 22:gx * 22 + 22].astype(int)
            if sub.max() < 8:
                continue
            b = sub >= 8
            s += (b.sum(0).std() + b.sum(1).std()) * 2 - b.mean() * 5
            c += 1
    return s / max(c, 1)
if __name__ == '__main__':
    W, H = (1024, 256)
    a = load_px('out1/Font0.gim', W, H, 4)
    print('baseline %.3f' % score(a))
    res = []
    for bx in (2, 4, 8, 16, 32):
        for by in (2, 4, 8, 16, 32):
            if H % by or W % bx:
                continue
            s = swap_tiles(a, bx, by)
            res.append((score(s), bx, by))
    res.sort(reverse=True)
    for sc, bx, by in res[:10]:
        print('  %dx%d %.3f' % (bx, by, sc))
    sc, bx, by = res[0]
    s = swap_tiles(a, bx, by)
    for i in (1, 3, 8):
        pass
