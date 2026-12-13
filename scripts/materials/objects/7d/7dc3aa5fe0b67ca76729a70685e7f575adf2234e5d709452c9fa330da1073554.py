"""PSP GIM 解析: 提取主图片像素 (支持 4bpp/8bpp indexed, 无调色板时按 nibble 当灰度)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct

def parse_gim(path):
    d = open(path, 'rb').read()
    off = 0
    blocks = []
    while off + 4 <= len(d):
        t, pad, size = struct.unpack('<HHI', d[off:off + 8])
        blocks.append((off, t, size))
        if size < 8:
            break
        off += size
    return (d, blocks)
d, blocks = parse_gim('out1/Font0.gim')
for off, t, size in blocks:
    print('blk off=%x type=0x%04x size=%d' % (off, t, size))
for off, t, size in blocks:
    if t == 2:
        hdr = d[off + 8:off + 8 + 12]
        print('img hdr', hdr.hex())
        hb = d[off + 8:off + 24]
        hs, w, h, bpp, dsize = struct.unpack('<HHHH I', hb[:12])
        print('headerSize?', hs, 'w', w, 'h', h, 'bpp', bpp, 'dsize', dsize)
