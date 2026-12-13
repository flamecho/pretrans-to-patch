"""穷举 PSP GIM swizzle 变体, 用"字形清晰度"打分挑出正确的。"""
import numpy as np, itertools, sys

def psp_swizzle_table(wu, hu, bx, by, swap_bytes=False):
    """生成 (dst_unit -> src_unit) 映射。wu=行内16B单元数, hu=行数,
       bx/by = 块内单元宽/高 (2的幂), 单元坐标低 log2 位互相交换。"""
    import math
    lx = int(math.log2(bx))
    ly = int(math.log2(by))
    m = []
    for uy in range(hu):
        row = []
        for ux in range(wu):
            nx = ux & ~((1 << lx) - 1) | uy & (1 << lx) - 1
            ny = uy & ~((1 << ly) - 1) | ux & (1 << ly) - 1
            row.append((ny, nx))
        m.append(row)
    return m

def glyph_score(a, w, h):
    """清晰度: 每个 16x16 单元内, 前景像素的二值图应有 strokes。用 (前景占比接近0.1) + 行/列投影的峰度。"""
    W = w // 16
    H = h // 16
    cells = a[:H * 16, :W * 16].reshape(H, 16, W, 16)
    s = 0.0
    cnt = 0
    for gy in range(0, H, 3):
        for gx in range(0, W, 3):
            c = cells[gy, :, gx, :].astype(float)
            if c.max() < 60:
                continue
            b = c > c.max() * 0.5
            cov = b.mean()
            rp = b.sum(1)
            cp = b.sum(0)
            var = rp.std() + cp.std()
            s += var * (1 - abs(cov - 0.12) * 3)
            cnt += 1
    return s / max(cnt, 1)
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    W, H = (1024, 128)
    off = len(d) - W * H
    src = np.frombuffer(d[off:off + W * H], dtype=np.uint8)
    wu = W // 16
    linear = src.reshape(H, W)
    print('baseline linear score %.3f' % glyph_score(linear, W, H))
    results = []
    for bx, by in ((8, 8), (4, 8), (8, 4), (4, 4), (16, 4), (4, 16), (2, 8), (8, 2), (16, 8), (32, 8), (64, 8), (2, 2)):
        for swap in (False, True):
            tbl = psp_swizzle_table(wu, H, bx, by)
            out = np.zeros_like(src)
            ok = True
            for uy in range(H):
                for ux in range(wu):
                    s = (uy * wu + ux) * 16
                    ny, nx = tbl[uy][ux]
                    if ny >= H or nx >= wu:
                        ok = False
                        break
                    dd = (ny * wu + nx) * 16
                    out[dd:dd + 16] = src[s:s + 16]
                if not ok:
                    break
            if not ok:
                continue
            sc = glyph_score(out.reshape(H, W), W, H)
            results.append((sc, bx, by))
    results.sort(reverse=True)
    for sc, bx, by in results[:12]:
        print('  block %dx%d score %.3f' % (bx, by, sc))
