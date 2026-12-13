"""玄武開伝 CAR 载荷：用已知明文（STCM2 头串）拟合 LZSS 族参数（不做偏移穷举）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
CAR = sys.argv[1]
CL = int(sys.argv[2])
d = open(CAR, 'rb').read()
body = d[CL * 2048:CL * 2048 + 61440]
KEYS = [b'STCM2 File Make By Minku', b'GLOBAL_DATA', b'CODE_START_']

def score(out):
    return sum((out.count(k) for k in KEYS))

def lzss(src, start, flag_first=True, msb=False, lit_one=True, len_hi=True, off12=True, win_pre=0):
    out = bytearray(win_pre)
    p = start
    n = len(src)
    while p < n and len(out) < 131072:
        if p >= n:
            break
        flags = src[p]
        p += 1
        for b in range(8):
            if p >= n:
                break
            bit = flags >> 7 - b & 1 if msb else flags >> b & 1
            is_lit = bit == 1 if lit_one else bit == 0
            if is_lit:
                out.append(src[p])
                p += 1
            else:
                if p + 2 > n:
                    return bytes(out)
                b1, b2 = (src[p], src[p + 1])
                p += 2
                if len_hi:
                    ln = (b1 >> 4) + 3
                    off = (b1 & 15) << 8 | b2
                else:
                    ln = (b1 & 15) + 3
                    off = (b1 & 240) << 4 | b2
                if off == 0 or off > len(out):
                    return bytes(out)
                q = len(out) - off
                for k in range(ln):
                    out.append(out[q + k])
    return bytes(out)
best = []
for start in (1,):
    for msb in (False, True):
        for lit_one in (True, False):
            for len_hi in (True, False):
                r = lzss(body, start, msb=msb, lit_one=lit_one, len_hi=len_hi)
                s = score(r)
                best.append((s, msb, lit_one, len_hi, r[:80]))
best.sort(reverse=True)
for s, msb, lit_one, len_hi, head in best:
    print('score=%d msb=%s lit1=%s lenhi=%s  %r' % (s, msb, lit_one, len_hi, head[:60]))
