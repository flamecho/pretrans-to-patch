import struct, re, sys, os

def a4(n):
    return n + 3 & ~3

def scan(path):
    d = open(path, 'rb').read()
    n = len(d)
    recs = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 16384 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t and len(raw) - len(t) < 4 and (a4(len(t)) == L):
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)):
                    recs.append((i, L, s))
        i += 4
    return recs
if __name__ == '__main__':
    recs = scan(sys.argv[1])
    for o, L, s in recs:
        if o >= int(sys.argv[2], 16):
            print(hex(o), L, repr(s))
