"""genbu 解码器（按 BOOT.BIN 0x6d8fc 主循环逐指令复现）
   table = 文件头 0x200 (256 x u16)
   s3 = table[0] 常量；s1 = table[1] 初始缓存
   pair code: 0=2 字面 / 1=输出 s1 / 2=输出 table[0] / 3=table[idx](1B) 并更新 s1
"""
import struct, sys
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'

def load():
    return open(CAR, 'rb').read()

def decode(d, fs, limit=None):
    tab = d[fs:fs + 512]
    ent = [tab[2 * i] | tab[2 * i + 1] << 8 for i in range(256)]
    s3 = ent[0]
    s1 = ent[1]
    p = fs + 512
    out = bytearray()
    while True:
        if limit is not None and len(out) >= limit:
            break
        if p >= len(d):
            break
        fl = d[p]
        p += 1
        for k in range(4):
            c = fl >> 2 * k & 3
            o = len(out)
            if c == 0:
                if p + 2 > len(d):
                    return (bytes(out), p)
                out += d[p:p + 2]
                p += 2
            elif c == 1:
                out += struct.pack('<H', s1)
            elif c == 2:
                out += struct.pack('<H', s3)
            else:
                if p >= len(d):
                    return (bytes(out), p)
                s1 = ent[d[p]]
                p += 1
                out += struct.pack('<H', s1)
    return (bytes(out), p)
if __name__ == '__main__':
    d = load()
    fs = int(sys.argv[1], 16) if len(sys.argv) > 1 else 4018688
    n = int(sys.argv[2], 16) if len(sys.argv) > 2 else 512
    o, p = decode(d, fs, n)
    print('out %d B, next src %#x' % (len(o), p))
    for i in range(0, min(len(o), 256), 16):
        row = o[i:i + 16]
        print('%06x  %-47s  %s' % (i, ' '.join(('%02x' % c for c in row)), ''.join((chr(c) if 32 <= c < 127 else '.' for c in row))))
    print(repr(o[:64]))
