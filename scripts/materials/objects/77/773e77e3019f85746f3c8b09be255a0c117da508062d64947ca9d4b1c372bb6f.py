"""渲染 GIM 字体图集：尝试多种 (offset,w,h,bpp) 组合 + PSP unswizzle，输出 PNG 供目视。"""
import struct, zlib, sys, itertools

def png_gray(w, h, pix, path):
    """pix: bytes len w*h (8bpp gray)"""
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw += pix[y * w:(y + 1) * w]

    def chunk(t, d):
        c = t + d
        return struct.pack('>I', len(d)) + c + struct.pack('>I', zlib.crc32(c) & 4294967295)
    out = b'\x89PNG\r\n\x1a\n'
    out += chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 0, 0, 0, 0))
    out += chunk(b'IDAT', zlib.compress(bytes(raw), 6))
    out += chunk(b'IEND', b'')
    open(path, 'wb').write(out)

def unswizzle_psp(data, w, h, bpp_len=16):
    """PSP 16-byte swizzle: 每 16 字节为一个单元，按 8x8 块重排。"""
    out = bytearray(len(data))
    bw = w * bpp_len // 16
    return out
if __name__ == '__main__':
    d = open(sys.argv[1], 'rb').read()
    print('file size', len(d))
