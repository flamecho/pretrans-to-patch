import struct, re, sys
NAME_OK = re.compile(b'^[A-Za-z0-9_./ -]+$')

def scan_TextAssets(b, start=0):
    out = []
    n = len(b)
    i = start
    while i + 8 < n:
        L1 = struct.unpack_from('<I', b, i)[0]
        if 1 <= L1 <= 200:
            nm = b[i + 4:i + 4 + L1]
            if NAME_OK.match(nm) and b'\x00' not in nm and re.search(b'[A-Za-z]', nm):
                p = i + 4 + L1
                p4 = p + 3 & ~3
                if p4 + 4 <= n:
                    L2 = struct.unpack_from('<I', b, p4)[0]
                    if 0 <= L2 <= 6000000 and p4 + 4 + L2 <= n:
                        data = b[p4 + 4:p4 + 4 + L2]
                        nxt = p4 + 4 + L2 + 3 & ~3
                        out.append((i, nm.decode('ascii'), L2, data))
                        i = nxt
                        continue
        i += 1
    return out
if __name__ == '__main__':
    b = open(sys.argv[1], 'rb').read()
    hdr = struct.unpack_from('>IIII', b, 0)
    doff = hdr[3]
    r = scan_TextAssets(b, doff)
    print('data_offset', hex(doff), 'found', len(r))
    for off, nm, L2, data in r[:60]:
        print(hex(off), nm, L2)
