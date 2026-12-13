"""M7 原型：flag 每字节 = 4 个 2-bit pair
   00 = 2 字面   11 = 字典项(1B，展开 2B)   10 = 2 字节 token   01 = 1 字节 token
字典 = 文件头 0x200 字节，256 项 × 2B，项 i 在 prefix[2i:2i+2]。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'
d = open(CAR, 'rb').read()

def dec_head(fs, ngroups=6):
    pre = d[fs:fs + 512]
    p = fs + 512
    out = bytearray()
    trace = []
    for _ in range(ngroups):
        fl = d[p]
        p += 1
        for k in range(4):
            code = fl >> 2 * k & 3
            if code == 0:
                b = d[p:p + 2]
                p += 2
                out += b
                trace.append(('lit2', b))
            elif code == 3:
                i = d[p]
                p += 1
                out += pre[2 * i:2 * i + 2]
                trace.append(('dict', i, pre[2 * i:2 * i + 2]))
            elif code == 2:
                b = d[p:p + 2]
                p += 2
                out += b'??'
                trace.append(('code10', b))
            else:
                b = d[p:p + 1]
                p += 1
                out += b'?'
                trace.append(('code01', b))
    return (bytes(out), trace)
if __name__ == '__main__':
    fs = int(sys.argv[1], 16) if len(sys.argv) > 1 else 4052992
    o, tr = dec_head(fs, 4)
    print(repr(o))
    for t in tr:
        print('   ', t)
