"""确定性实现: 对 4bpp 512x512, 生成像素->源字节位置映射并验证 bijection。
   PSP GS swizzle (16bpp/8bpp/4bpp 通用): 
     以 16 字节为最小单位 (unit). unit 索引 u = y*W_units + x.
     swizzle: 交换 u 的 bit[0..2] 与 y 的 bit[0..2] (即 8x8 unit 块)。
   4bpp: 1 unit(16B) = 32 像素。"""
import numpy as np

def biject_check(perm, n):
    return len(set(perm)) == n and max(perm) < n

def build_perm4bpp(W, H, bx, by):
    """返回 src_pos[dst] = 源像素索引; 先在 unit 层面重排, unit 内 32 像素有序。"""
    uw = W // 32
    n = W * H
    dst = np.empty(n, dtype=np.int64)
    for uy in range(H):
        for ux in range(uw):
            su = uy * uw + ux
            dx = ux & ~(bx - 1) | uy & bx - 1
            dy = uy & ~(by - 1) | ux & by - 1
            if dy >= H or dx >= uw:
                return None
            du = dy * uw + dx
            for k in range(32):
                dst[du * 32 + k] = su * 32 + k
    return dst

def to_px(b, W, H):
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p

def score(a, W, H):
    s = 0
    c = 0
    for gy in range(0, H // 22, 3):
        for gx in range(0, W // 22, 3):
            sub = a.reshape(H, W)[gy * 22:gy * 22 + 22, gx * 22:gx * 22 + 22].astype(int)
            if sub.max() < 8:
                continue
            bl = sub >= 8
            rp = bl.sum(1)
            s += rp.std() * 3 - (rp == 0).sum() * 1.5
            c += 1
    return s / max(c, 1)
if __name__ == '__main__':
    d = open('out1/FullFont0.gim', 'rb').read()
    b = np.frombuffer(d[len(d) - 131072:], dtype=np.uint8).copy()
    W, H = (512, 512)
    px = to_px(b, W, H)
    print('raw %.2f' % score(px, W, H))
    res = []
    for bx in (1, 2, 4, 8, 16):
        if bx & bx - 1 or by & by - 1:
            continue
        for by in (1, 2, 4, 8, 16):
            p = build_perm4bpp(W, H, bx, by)
            if p is None:
                continue
            if not biject_check(list(p), W * H):
                continue
            out = px[p]
            res.append((score(out, W, H), bx, by))
    res.sort(reverse=True)
    for r in res[:8]:
        print('  bx=%d by=%d %.2f' % r)
