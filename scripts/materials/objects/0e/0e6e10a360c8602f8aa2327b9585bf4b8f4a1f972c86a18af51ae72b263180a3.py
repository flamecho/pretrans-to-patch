import sys, os, struct
SEC = 2048

def read_blocks(f, lba, length):
    f.seek(lba * SEC)
    return f.read(length)

def parse_dir(f, lba, size):
    data = read_blocks(f, lba, size)
    out = []
    i = 0
    while i < len(data):
        ln = data[i]
        if ln == 0:
            i = (i // SEC + 1) * SEC
            continue
        rec = data[i:i + ln]
        ext_lba = struct.unpack_from('<I', rec, 2)[0]
        dsize = struct.unpack_from('<I', rec, 10)[0]
        flags = rec[25]
        nlen = rec[32]
        name = rec[33:33 + nlen]
        i += ln
        if name in (b'\x00', b'\x01'):
            continue
        if b';1' in name:
            name = name.split(b';1')[0]
        out.append((name, ext_lba, dsize, flags))
    return out

def walk(f, lba, size, prefix, out):
    for name, elba, dsize, flags in parse_dir(f, lba, size):
        try:
            nm = name.decode('cp932')
        except Exception:
            nm = name.decode('latin1')
        p = prefix + nm
        if flags & 2:
            walk(f, elba, dsize, p + '/', out)
        else:
            out.append((p, elba, dsize))
    return out

def main():
    iso, dest = (sys.argv[1], sys.argv[2])
    want = sys.argv[3:]
    with open(iso, 'rb') as f:
        pvd = read_blocks(f, 16, SEC)
        root = pvd[156:156 + 34]
        rlba = struct.unpack_from('<I', root, 2)[0]
        rsize = struct.unpack_from('<I', root, 10)[0]
        files = walk(f, rlba, rsize, '', [])
        for p, lba, size in files:
            if want and (not any((w.lower() in p.lower() for w in want))):
                continue
            o = os.path.join(dest, p)
            os.makedirs(os.path.dirname(o), exist_ok=True)
            with open(o, 'wb') as g:
                g.write(read_blocks(f, lba, size))
            print('%10d  %s' % (size, p))
if __name__ == '__main__':
    main()
