"""扫描 STCM2 码段中形如 [u32 op][u32 n][u32 len][string] 的记录"""
import struct, sys, re

def is_text(b):
    if len(b) < 2 or b[-1] != 0:
        return None
    s = b.rstrip(b'\x00')
    if not s:
        return None
    try:
        t = s.decode('cp932')
    except:
        return None
    for c in t:
        o = ord(c)
        if o < 32 and c not in '\n\t':
            return None
        if c == '�':
            return None
    if not t:
        return None
    return t

def scan(o, lo, hi):
    res = []
    p = lo
    while p + 12 <= hi:
        op, n, ln = struct.unpack_from('<III', o, p)
        if op > 512 or n > 32:
            p += 4
            continue
        if ln < 4 or ln > 2048 or ln % 4:
            p += 4
            continue
        if p + 12 + ln > hi:
            p += 4
            continue
        t = is_text(o[p + 12:p + 12 + ln])
        if t is None:
            p += 4
            continue
        res.append((p, op, n, ln, t))
        p += 12 + ln
    return res
if __name__ == '__main__':
    f = sys.argv[1]
    o = open(f, 'rb').read()
    lo = 144
    hi = o.find(b'EXPORT_DATA')
    res = scan(o, lo, hi)
    print('records', len(res), 'code', hex(lo), hex(hi))
    for r in res[:60]:
        print('%06x op=%-4d n=%-2d len=%-4d %r' % (r[0], r[1], r[2], r[3], r[4][:60]))
