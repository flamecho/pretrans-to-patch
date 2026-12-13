import struct, re, sys
NAME_OK = re.compile(b'^[A-Za-z0-9_./ -]+$')

def scan(b, start, minlen=100):
    out = []
    n = len(b)
    i = start
    while i + 8 < n:
        L1 = struct.unpack_from('<I', b, i)[0]
        if 1 <= L1 <= 200:
            nm = b[i + 4:i + 4 + L1]
            if NAME_OK.match(nm) and b'\x00' not in nm and re.search(b'[A-Za-z]', nm):
                p = i + 4 + L1 + 3 & ~3
                if p + 4 <= n:
                    L2 = struct.unpack_from('<I', b, p)[0]
                    if minlen <= L2 <= 6000000 and p + 4 + L2 <= n:
                        out.append((i, nm.decode(), L2, b[p + 4:p + 4 + L2]))
                        i = p + 4 + L2 + 3 & ~3
                        continue
        i += 1
    return out
if __name__ == '__main__':
    b = open(sys.argv[1], 'rb').read()
    doff = struct.unpack_from('>IIII', b, 0)[3]
    for mn in (40, 100, 150, 200):
        r = scan(b, doff, mn)
        print('minlen', mn, '->', len(r))
    r = scan(b, doff, 150)
    names = sorted((x[1] for x in r))
    print('names:', names[:20], '...', names[-10:])
