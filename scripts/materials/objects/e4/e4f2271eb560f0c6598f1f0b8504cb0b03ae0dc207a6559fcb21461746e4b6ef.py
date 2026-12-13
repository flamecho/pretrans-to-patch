"""结构化求解 token 语义：已知明文 = STCM2 头 32B + GLOBAL_DATA@0x50 + CODE_START_@0x70。
不穷举偏移，只枚举「字段布局 × 字节序 × bias × 源地址公式」少量组合。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
CAR = 'PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR'
d = open(CAR, 'rb').read()
FILE = 4018176
prefix = d[FILE:FILE + 512]
body = d[FILE + 512:FILE + 61440]
HDR = b'STCM2 File Make By Minku 06.0' + b'\x00\x00\x00'

def known(out):
    n = 0
    for i, ch in enumerate(HDR):
        if i < len(out) and out[i] == ch:
            n += 1
        else:
            break
    s = 0
    if out[80:91] == b'GLOBAL_DATA':
        s += 1
    if out[112:123] == b'CODE_START_':
        s += 1
    return (n, s)

def fields(w, layout):
    if layout == 0:
        return (w >> 12, w & 4095)
    if layout == 1:
        return (w & 15, w >> 4)
    if layout == 2:
        return (w >> 11, w & 2047)
    if layout == 3:
        return (w >> 10, w & 1023)
    if layout == 4:
        return (w & 31, w >> 5)
    if layout == 5:
        return (w >> 8 & 15, (w & 15) << 8 | w >> 4 & 15)

def dec(win, be, layout, bias, srcmode, limit=1024):
    out = bytearray(win)
    i = 0
    n = len(body)
    while len(out) < limit and i < n:
        fl = body[i]
        i += 1
        for t in range(8):
            if i >= n:
                return bytes(out)
            if fl >> t & 1:
                if i + 1 >= n:
                    return bytes(out)
                w = body[i] << 8 | body[i + 1] if be else body[i] | body[i + 1] << 8
                i += 2
                ln0, off = fields(w, layout)
                ln = ln0 + bias
                if ln <= 0:
                    return bytes(out)
                if srcmode == 0:
                    q = len(out) - off
                elif srcmode == 1:
                    q = off
                elif srcmode == 2:
                    q = 512 - off
                else:
                    q = len(out) - off - 512
                if q < 0 or q >= len(out):
                    return bytes(out)
                for k in range(ln):
                    p = q + k
                    if p >= len(out):
                        out.append(out[len(out) - 1])
                    else:
                        out.append(out[p])
            else:
                out.append(body[i])
                i += 1
    return bytes(out)
res = []
for winname, win in (('empty', b''), ('prefix', prefix)):
    for be in (False, True):
        for layout in range(6):
            for bias in range(0, 5):
                for sm in range(4):
                    o = dec(win, be, layout, bias, sm)
                    h, s = known(o)
                    res.append((h, s, winname, be, layout, bias, sm, o[:40]))
res.sort(key=lambda x: (-x[0], -x[1]))
print('top:')
for r in res[:6]:
    print('pre=%d anchors=%d win=%s be=%s layout=%d bias=%d src=%d  %r' % r)
print('best header prefix:', max((r[0] for r in res)))
