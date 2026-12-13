"""标准 PSP 纹理 swizzle 逆变换 (PSPSDK), 8bpp 图。"""
import sys

def unswizzle(src, w, h):
    """8bpp: 每像素 1 字节; swizzle 单位 = 16 字节。
       行内单元数 wu = w//16。单元的 (ux,uy) 交换低 3 位。"""
    dst = bytearray(len(src))
    wu = w // 16
    for uy in range(h):
        for ux in range(wu):
            s = (uy * wu + ux) * 16
            dx = ux & ~7 | uy & 7
            dy = uy & ~7 | ux & 7
            d = (dy * wu + dx) * 16
            if d + 16 <= len(dst):
                dst[d:d + 16] = src[s:s + 16]
    return bytes(dst)

def show(buf, w, glyphs, tag, thr=64):
    print('=== %s ===' % tag)
    for g in glyphs:
        gx = g % 64 * 16
        gy = g // 64 * 16
        print('--- g%d ---' % g)
        for y in range(16):
            base = (gy + y) * w + gx
            print(''.join(('#' if buf[base + x] > 160 else '+' if buf[base + x] > 64 else '.' if buf[base + x] > 16 else ' ' for x in range(16))))
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    W, H = (1024, 128)
    off = len(d) - W * H
    src = d[off:off + W * H]
    show(src, W, [0, 1], 'raw linear')
    show(unswizzle(src, W, H), W, [0, 1, 2, 3], 'unswizzle 8x8')
