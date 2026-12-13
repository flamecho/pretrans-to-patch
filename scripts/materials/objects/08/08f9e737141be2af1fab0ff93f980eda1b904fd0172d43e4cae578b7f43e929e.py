"""穷举 4bpp 字节级 swizzle, 用"字形行投影连续性"打分。"""
import numpy as np, math

def load(path):
    d = open(path, 'rb').read()
    n = 131072
    return np.frombuffer(d[len(d) - n:], dtype=np.uint8).copy()

def to_px(b, W, H):
    p = np.empty(W * H, dtype=np.uint8)
    p[0::2] = b >> 4 & 15
    p[1::2] = b & 15
    return p.reshape(H, W)

def swz(b, W, H, bx, by, uw_shift=0):
    uw = W // 32
    lx = int(math.log2(bx))
    ly = int(math.log2(by))
    out = np.zeros_like(b)
    for uy in range(H):
        for ux in range(uw):
            s = (uy * uw + ux) * 16
            nx = ux & ~((1 << lx) - 1) | uy & (1 << lx) - 1
            ny = uy & ~((1 << ly) - 1) | ux & (1 << ly) - 1
            if ny < H and nx < uw:
                out[(ny * uw + nx) * 16:(ny * uw + nx) * 16 + 16] = b[s:s + 16]
    return out

def score(a, W, H):
    """字形区(非空)的行投影应平滑且大部分行有笔画; 空带少"""
    Hc = H // 22
    Wc = W // 22
    s = 0
    c = 0
    for gy in range(0, Hc, 3):
        for gx in range(0, Wc, 3):
            sub = a[gy * 22:gy * 22 + 22, gx * 22:gx * 22 + 22].astype(int)
            if sub.max() < 8:
                continue
            b = sub >= 8
            rp = b.sum(1)
            blank = (rp == 0).sum()
            s += rp.std() * 3 - blank * 1.5
            c += 1
    return s / max(c, 1)
if __name__ == '__main__':
    b = load('out1/FullFont0.gim')
    for W, H in ((512, 512), (1024, 256), (256, 1024)):
        best = []
        for bx in (2, 4, 8, 16, 32):
            for by in (2, 4, 8, 16, 32):
                if W % bx or H % by:
                    continue
                s = swz(b, W, H, bx, by)
                best.append((score(to_px(s, W, H), W, H), bx, by))
        best.sort(reverse=True)
        print('W=%d H=%d  raw=%.2f  best=%s' % (W, H, score(to_px(b, W, H), W, H), best[:3]))
