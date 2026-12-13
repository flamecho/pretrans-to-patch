import struct, sys, os

def entries(path):
    f = open(path, 'rb')
    f.seek(16 * 2048)
    d = f.read(2048)
    rl = struct.unpack('<I', d[156:160])[0]
    rb = struct.unpack('<I', d[158:162])[0]
    out = []

    def walk(lba, length, prefix):
        f.seek(lba * 2048)
        buf = f.read(length)
        i = 0
        while i < len(buf):
            rl2 = buf[i]
            if rl2 == 0:
                i = (i // 2048 + 1) * 2048
                if i >= len(buf):
                    break
                continue
            ext = buf[i + 25]
            nlen = buf[i + 32]
            name = buf[i + 33:i + 33 + nlen]
            off = struct.unpack('<I', buf[i + 2:i + 6])[0]
            size = struct.unpack('<I', buf[i + 10:i + 14])[0]
            if nlen == 1 and name[0] in (0, 1):
                i += rl2
                continue
            nm = name.decode('latin1')
            full = prefix + '/' + nm
            if ext == 2:
                out.append((full + '/', off, size, 2))
                walk(off, size, full)
            else:
                out.append((full, off, size, 0))
            i += rl2
    walk(rb, rl, path.split('/')[-1])
    return out
if __name__ == '__main__':
    for e in entries(sys.argv[1]):
        print(e[0], e[1], e[2], e[3])
