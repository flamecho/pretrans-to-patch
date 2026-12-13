# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""MODE1/2352 · MODE2/2352 裸镜像 -> 2048 用户数据 ISO

用法: python tools/cd_bin2iso.py <in.bin> <out.iso>
MODE2 Form1: 每扇区 2352 B，用户数据在 +24；用同步头 00 FF..FF 00 判定。
"""
import sys, os

def conv(src, dst):
    n = os.path.getsize(src) // 2352
    with open(src, 'rb') as fi, open(dst, 'wb') as fo:
        for i in range(n):
            fi.seek(i * 2352)
            s = fi.read(2352)
            if len(s) < 2352:
                break
            mode = s[15]
            off = 24 if mode == 2 else 16
            fo.write(s[off:off + 2048])
    print('sectors=%d -> %s (%d B)' % (n, dst, os.path.getsize(dst)))
if __name__ == '__main__':
    conv(sys.argv[1], sys.argv[2])
