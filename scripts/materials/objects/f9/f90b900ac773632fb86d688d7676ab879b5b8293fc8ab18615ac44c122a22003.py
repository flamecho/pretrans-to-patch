"""PSP GIM unswizzle + 尝试多种解释，dump 字形 ASCII。"""
import sys

def unswizzle(data, w, h, bpp=1):
    """PSP swizzle: 数据按 16 字节单元重排，块大小 8x8 单元 (即 128x8 或依赖宽度)。
       通用公式: for each 16B unit index i in row-major:
         newpos = swizzled position
       使用已知 PSP 公式:
         block_x = 16 // bytesPerPixel? 
       这里采用标准 ps2/psp 'texture swizzle' with block 16x8 pixels for 8bpp? 
       我们用逐 16 字节 unit 重排 (最通用):"""
    out = bytearray(len(data))
    units = len(data) // 16
    wu = w * bpp // 16
    hu = h
    if wu * hu != units:
        return bytes(out)
    for y in range(hu):
        for x in range(wu):
            src = (y * wu + x) * 16
            blk = x // 8
            off_x = x % 8
            nx = blk * 8 + y % 8 * 1 + 0
    return bytes(out)

def unsw_psp16(data, w, h):
    """标准 PSP 16bpp swizzle 的逆变换"""
    out = bytearray(len(data))
    n = len(data)
    wu = w * 2 // 16
    if wu * h * 16 != n:
        return None
    for y in range(h):
        for u in range(wu):
            s = (y * wu + u) * 16
            d_u = u & ~7 | y & 7
            d_y = y & ~7 | u & 7
            d = (d_y * wu + d_u) * 16
            out[d:d + 16] = data[s:s + 16]
    return bytes(out)
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    W, H = (1024, 128)
    off = len(d) - W * H
    pix = bytearray(d[off:off + W * H])
    out = bytearray(len(pix))
    wu = W // 16
    for y in range(H):
        for u in range(wu):
            s = (y * wu + u) * 16
            d_u = u & ~7 | y & 7
            d_y = y & ~7 | u & 7
            dd = (d_y * wu + d_u) * 16
            if dd + 16 <= len(out):
                out[dd:dd + 16] = pix[s:s + 16]
    for g in range(4):
        gx = g % 64 * 16
        gy = g // 64 * 16
        print('--- glyph %d ---' % g)
        for y in range(16):
            base = (gy + y) * W + gx
            print(''.join(('#' if out[base + x] > 128 else '+' if out[base + x] > 32 else '.' if out[base + x] > 8 else ' ' for x in range(16))))
