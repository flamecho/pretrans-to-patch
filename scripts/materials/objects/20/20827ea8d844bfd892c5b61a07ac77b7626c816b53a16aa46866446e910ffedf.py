"""STCM2L 结构探查：按顺序打印字符串记录及其头部字段。"""
import struct, sys, re
A4 = lambda n: n + 3 & ~3

def scan(path):
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 65536 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    node = None
                    hdr = None
                    if i >= 24:
                        hdr = struct.unpack_from('<6I', d, i - 24)
                        if hdr[0] == 1 and hdr[1] == 4 and (hdr[3] == 0) and (hdr[5] == 1):
                            node = hdr[2]
                    a1 = None
                    h8 = None
                    if i >= 32:
                        h8 = struct.unpack_from('<8I', d, i - 32)
                        if h8[0] == 1073741824 and h8[2] == h8[1] + 1:
                            a1 = h8[1]
                    out.append((i, L, s, node, a1, hdr, h8))
        i += 4
    return out
if __name__ == '__main__':
    path = sys.argv[1]
    pat = sys.argv[2] if len(sys.argv) > 2 else None
    recs = scan(path)
    for k, (i, L, s, node, a1, hdr, h8) in enumerate(recs):
        if pat and pat not in s:
            continue
        print('%5d off=%#08x L=%#06x node=%s a1=%s hdr=%s h8=%s' % (k, i, L, node, a1, hdr, h8))
        print('       %r' % s)
