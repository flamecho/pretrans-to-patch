"""GIM 4bpp atlas: 直接在字节层面 unswizzle, 再展开 4bpp。"""
import numpy as np, math, sys

def load_wrapped(path):
    """返回字节数组 (131072)。"""
    d = open(path, 'rb').read()
    return np.frombuffer(d[len(d) - 131072:], dtype=np.uint8).copy()

def unswz_bytes(b, W, H, bx, by, bytespp=1):
    """b: 原始字节; W,H 像素; 每像素 bytespp=0.5(4bpp) 处理为每 16B 单元=32像素"""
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
                dd = (ny * uw + nx) * 16
                out[dd:dd + 16] = b[s:s + 16]
    return out

def to_px(b, W, H):
    px = np.empty(W * H, dtype=np.uint8)
    px[0::2] = b >> 4 & 15
    px[1::2] = b & 15
    return px.reshape(H, W)

def show(a, x, y, w=22, h=22, tag=''):
    print('--- %s (%d,%d) ---' % (tag, x, y))
    s = a[y:y + h, x:x + w]
    for yy in range(h):
        print(''.join(('#' if s[yy, xx] >= 8 else '+' if s[yy, xx] >= 4 else '.' if s[yy, xx] >= 1 else ' ' for xx in range(w))))
if __name__ == '__main__':
    b = load_wrapped('out1/Font0.gim')
    W, H = (1024, 256)
    for bx, by in ((8, 8), (4, 8), (8, 4), (4, 4), (2, 8), (8, 2), (2, 4), (4, 2), (16, 8), (8, 16), (32, 8)):
        u = unswz_bytes(b, W, H, bx, by)
        a = to_px(u, W, H)
        print('=== %dx%d ===' % (bx, by))
        show(a, 0, 0, tag='raw0')
