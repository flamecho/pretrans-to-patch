"""通用 hex dump + cp932 双字节解码 (可指定文件)"""
import sys, os
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252

def dec2(e, i):
    if i + 1 >= len(e):
        return None
    a, b = (e[i], e[i + 1])
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        c = bytes([a, b]).decode('cp932')
        return c if c else None
    except Exception:
        return None

def dump(e, lo, hi, width=16):
    i = lo
    while i < hi:
        row = e[i:i + width]
        hx = ' '.join(('%02x' % b for b in row))
        s2 = []
        j = i
        while j < min(i + width, hi):
            c = dec2(e, j)
            if c:
                s2.append(c)
                j += 2
            else:
                s2.append('.')
                j += 1
        print('%08x  %-47s  %s' % (i, hx, ''.join(s2)))
        i += width
if __name__ == '__main__':
    p = sys.argv[1]
    lo = int(sys.argv[2], 0)
    hi = int(sys.argv[3], 0)
    d = open(p, 'rb').read()
    if hi == 0 or hi > len(d):
        hi = len(d)
    dump(d, lo, hi)
