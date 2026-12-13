import sys, struct, collections

def parse(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'XFIR', d[:4]
    codec = d[8:12]
    imap_len = struct.unpack('<I', d[16:20])[0]
    im = d[20:20 + imap_len]
    mmap_off = struct.unpack('<I', im[4:8])[0]
    tag = d[mmap_off:mmap_off + 4]
    mmap_len = struct.unpack('<I', d[mmap_off + 4:mmap_off + 8])[0]
    mm = d[mmap_off + 8:mmap_off + 8 + mmap_len]
    hdrlen, entrylen = struct.unpack('<HH', mm[0:4])
    count = struct.unpack('<I', mm[4:8])[0]
    ents = []
    p = hdrlen
    for i in range(count):
        t = mm[p:p + 4]
        ln, off = struct.unpack('<II', mm[p + 4:p + 12])
        flags = struct.unpack('<H', mm[p + 12:p + 14])[0]
        link = struct.unpack('<i', mm[p + 16:p + 20])[0]
        ents.append((t, ln, off, flags, link))
        p += entrylen
    return (d, codec, ents)
if __name__ == '__main__':
    d, codec, ents = parse(sys.argv[1])
    print('codec', codec, 'size', len(d), 'entries', len(ents))
    c = collections.Counter((e[0] for e in ents))
    for k, v in c.most_common(40):
        print(k, v)
    print('--- first 10')
    for e in ents[:10]:
        print(e)
