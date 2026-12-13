import struct, sys, os
SECTOR = 2048

def _u32le(b, o):
    return struct.unpack_from('<I', b, o)[0]

def read_pvd(f):
    f.seek(16 * SECTOR)
    d = f.read(SECTOR)
    assert d[1:6] == b'CD001', 'not ISO9660'
    rec = d[156:156 + 34]
    root_lba = _u32le(rec, 2)
    root_size = _u32le(rec, 10)
    return (root_lba, root_size, d[8:40].decode('latin1').strip(), d[40:72].decode('latin1').strip())

def walk(f, lba, size, prefix, out):
    f.seek(lba * SECTOR)
    buf = f.read(size)
    i = 0
    while i < len(buf):
        rl = buf[i]
        if rl == 0:
            i = (i // SECTOR + 1) * SECTOR
            continue
        if i + rl > len(buf):
            break
        rec = buf[i:i + rl]
        ext = rec[25]
        nlen = rec[32]
        name = rec[33:33 + nlen]
        off = _u32le(rec, 2)
        sz = _u32le(rec, 10)
        if nlen == 1 and name[0] in (0, 1):
            i += rl
            continue
        nm = name.decode('latin1').rstrip(';1').rstrip('.')
        full = prefix + '/' + nm
        if ext & 2:
            out.append((full + '/', off, sz, 2))
            walk(f, off, sz, full, out)
        else:
            out.append((full, off, sz, 0))
        i += rl

def entries(path):
    f = open(path, 'rb')
    root_lba, root_size, sysid, volid = read_pvd(f)
    out = []
    walk(f, root_lba, root_size, '', out)
    return out

def extract_one(path, off, size, dest):
    with open(path, 'rb') as f:
        f.seek(off * SECTOR)
        data = f.read(size)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'wb') as g:
        g.write(data)
    return len(data)
if __name__ == '__main__':
    iso = sys.argv[1]
    for e in entries(iso):
        print(f"{e[1]:>10} {e[2]:>12}  {('D' if e[3] == 2 else ' ')} {e[0]}")
