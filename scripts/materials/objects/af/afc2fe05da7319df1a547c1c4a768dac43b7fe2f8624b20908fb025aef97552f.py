"""THEDAT.CAR 脚本体解压（结构已定，offset 基准待定）。

已证（L0，逐字节）:
  体从文件 0x200 起；0x200 = 第一个 flag 字节，0x201 起为 token 流
  [1 flag][8 tokens]；flag bit i（LSB 先）= token i 为 match；match = 2 字节
  len = (w>>12) + LENBIAS   （w = 小端 u16）

未定: w 低 12 位的语义（offset 基准/字节序）。用 --scan 打印每个 match 的候选源位置。
"""
import struct, sys
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'

def dirs(d):
    BLK = 61440
    cur, out = (0, [])
    for _ in range(9):
        base = cur + 30
        off, fs = (0, [])
        while off + 6 <= BLK:
            i, f2, sz = struct.unpack_from('<HHH', d, cur * 2048 + off)
            if f2 == 0:
                break
            fs.append((i, f2, sz, base))
            base += sz if sz else f2
            off += 6
        out.append((cur, fs))
        cur = base
    return out

def decode(src, start=512, lenbias=1, be=False, base=0, outmax=262144):
    out = bytearray(src[:start])
    i = start
    n = len(src)
    log = []
    while len(out) - start < outmax and i < n:
        fl = src[i]
        i += 1
        for t in range(8):
            if i >= n:
                return (bytes(out), log)
            if fl >> t & 1:
                if i + 1 >= n:
                    return (bytes(out), log)
                w = src[i] << 8 | src[i + 1] if be else src[i] | src[i + 1] << 8
                i += 2
                ln = (w >> 12) + lenbias
                off = w & 4095
                src_pos = len(out) - off + base
                log.append((len(out), ln, off, src_pos))
                for _ in range(ln):
                    p = len(out) - off + base
                    out.append(out[p] if 0 <= p < len(out) else 0)
            else:
                out.append(src[i])
                i += 1
    return (bytes(out), log)
if __name__ == '__main__':
    d = open(CAR, 'rb').read()
    cl = int(sys.argv[1]) if len(sys.argv) > 1 else 1962
    sz = int(sys.argv[2]) if len(sys.argv) > 2 else 17
    f = d[cl * 2048:(cl + sz) * 2048]
    o, log = decode(f, be=False, lenbias=1)
    print(repr(o[512:560]))
    print('GLOBAL_DATA @', hex(o.find(b'GLOBAL_DATA')), ' CODE_START_ @', hex(o.find(b'CODE_START_')))
    for e in log[:12]:
        print('  out %#x len %d off %#x -> src %#x' % e)
