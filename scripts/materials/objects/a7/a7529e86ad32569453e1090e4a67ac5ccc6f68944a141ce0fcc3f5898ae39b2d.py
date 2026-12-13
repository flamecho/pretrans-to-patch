"""GIM 字体图集: 512x512 4bpp, 22x22 单元, 穷举 swizzle 求清晰字形。"""
import numpy as np, struct, math

def load(path, W=512, H=512, bpp=4):
    d = open(path, 'rb').read()
    b = np.frombuffer(d[len(d) - W * H * bpp // 8:], dtype=np.uint8)
    if bpp == 4:
        px = np.empty(len(b) * 2, dtype=np.uint8)
        px[0::2] = b >> 4 & 15
        px[1::2] = b & 15
    else:
        px = b.copy()
    return px[:W * H].reshape(H, W)

def unswz(a, bx, by):
    """以 16 像素宽 的单元做块交换 (bx,by 像素块)"""
    H, W = a.shape
    uw = W // 16
    lx = int(math.log2(bx))
    ly = int(math.log2(by))
    out = np.zeros_like(a)
    for uy in range(H):
        for ux in range(uw):
            nx = ux & ~((1 << lx) - 1) | uy & (1 << lx) - 1
            ny = uy & ~((1 << ly) - 1) | ux & (1 << ly) - 1
            if ny < H and nx < uw:
                out[:, 0:0] = 0
                out[ny:ny + 1, nx * 16:nx * 16 + 16] = a[uy:uy + 1, ux * 16:ux * 16 + 16]
    return out

def show(a, x, y, w=22, h=22, uni=None):
    print('--- (%d,%d) U+%s ---' % (x, y, '%04X' % uni if uni else '?'))
    sub = a[y:y + h, x:x + w]
    for yy in range(h):
        print(''.join(('#' if sub[yy, xx] >= 8 else '+' if sub[yy, xx] >= 4 else '.' if sub[yy, xx] >= 1 else ' ' for xx in range(w))))
if __name__ == '__main__':
    a = load('out1/Font0.gim')
    nd = open('out1/FontData.l', 'rb').read()
    recs = [struct.unpack('<6H', nd[i * 12:i * 12 + 12]) for i in range(len(nd) // 12)]
    show(a, 0, 0, uni=recs[23][4])
    for bx, by in ((8, 8), (4, 8), (8, 4), (4, 4), (16, 8), (8, 16), (2, 4), (4, 2)):
        b = unswz(a, bx, by)
        print('=== swizzle block %dx%d ===' % (bx, by))
        show(b, 0, 0, uni=recs[23][4])
