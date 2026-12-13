"""区间 hex dump + 逐字节注解: 尝试 2 字节 cp932 / 单字节假名 两种读法并列显示"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_final2 as E
LEAD = E.LEAD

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

def dec1(b):
    if 160 <= b <= 223:
        try:
            return bytes([130, b]).decode('cp932')
        except Exception:
            return None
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
                s2.append('·')
                j += 1
        s1 = []
        j = i
        while j < min(i + width, hi):
            c = dec2(e, j)
            if c and (not 130 <= e[j] <= 130):
                s1.append(c)
                j += 2
            else:
                c1 = dec1(e[j])
                s1.append(c1 if c1 else dec2(e, j) or '·')
                j += 1
        print('%08x  %-47s  %s' % (i, hx, ''.join(s2)))
        print('          %-47s  %s' % ('', ''.join(s1)))
        i += width
if __name__ == '__main__':
    base = sys.argv[1]
    ei = int(sys.argv[2])
    lo = int(sys.argv[3], 0)
    hi = int(sys.argv[4], 0)
    ents = E.entries(base)
    dump(ents[ei], lo, hi)
