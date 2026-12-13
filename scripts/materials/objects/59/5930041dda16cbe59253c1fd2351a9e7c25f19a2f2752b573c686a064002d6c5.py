raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('PSP_GAME/USRDIR/FUSHIDATA/UNION/THEDAT.CAR', 'rb').read()
cl, sz = (1962, 17)
b = d[cl * 2048:(cl + sz) * 2048]
START = 512
KNOWN = [(b'STCM2 File Make By Minku 06.0', 0), (b'GLOBAL_DATA', 80), (b'CODE_START_', 112)]

def decode(src, nout, lsb, inv, layout, bias):
    out = bytearray()
    i = 0
    n = len(src)
    while len(out) < nout and i < n:
        fl = src[i]
        i += 1
        for t in range(8):
            if i >= n:
                break
            bit = fl >> t & 1 if lsb else fl >> 7 - t & 1
            ismatch = bit == 1 if not inv else bit == 0
            if ismatch:
                if i + 1 >= n:
                    return out
                w = src[i] | src[i + 1] << 8
                if layout == 'hi_len':
                    ln = w >> 12 & 15
                    off = w & 4095
                elif layout == 'lo_len':
                    ln = w & 15
                    off = w >> 4
                elif layout == 'hi_len_be':
                    ln = w >> 4 & 15
                    off = (w >> 8 & 255) << 4 | w & 15
                else:
                    ln = w & 15
                    off = w >> 4 & 4095
                i += 2
                out += bytes([0]) * min(ln + bias, 64)
            else:
                out.append(src[i])
                i += 1
    return out
for lsb in (1, 0):
    for inv in (0, 1):
        for layout in ('hi_len', 'lo_len'):
            for bias in (0, 3):
                o = decode(b[START:], 1024, lsb, inv, layout, bias)
                s = o.find(b'STCM2 File')
                g = o.find(b'GLOBAL_DATA')
                c = o.find(b'CODE_START_')
                if s == 0 and g > 0:
                    print('HIT lsb', lsb, 'inv', inv, layout, 'bias', bias, 'GLOBAL@', hex(g), 'CODE@', hex(c))
