"""篠田新宿探偵事務所 唐獅子牡丹 (KiriKiri Z) XP3 extractor.

data.xp3 layout notes
---------------------
* The file header (0x00) is 0x28 bytes:  magic(11) + ... + u32 index_ptr(0x20).
  The 11-byte magic of the *index chunk* is scrambled, so the index is located
  empirically: the zlib stream sits at index_ptr+0x13 while the pointer itself
  is stored mangled.  We simply scan the tail for the zlib stream.
* index chunk = [11-byte magic][u64 index_size][zlib stream]
* per-file entries: File > info(name utf-16le @20) + segm(28B: flag,off,osz,csz)
* segment flag bit0 == zlib compressed (offsets are absolute in the archive).

Usage:
    python shinoda_extract.py <data.xp3> <outdir> [ext ...]
"""
import struct, zlib, os, sys

def find_index(fh, fsize):
    """locate & inflate the compressed index; return raw index bytes."""
    WIN = 1 << 20
    start = max(0, fsize - WIN)
    fh.seek(start)
    buf = fh.read()
    for i in range(len(buf) - 2):
        if buf[i] == 120 and buf[i + 1] in (1, 94, 156, 218):
            try:
                out = zlib.decompress(buf[i:])
                if out[:4] == b'File' and len(out) > 10000:
                    return out
            except Exception:
                pass
    raise RuntimeError('index zlib stream not found')

def parse_index(out):
    files = []
    p = 0
    while p + 12 <= len(out):
        tag = out[p:p + 4]
        size = struct.unpack_from('<Q', out, p + 4)[0]
        payload = out[p + 12:p + 12 + size]
        if tag != b'File':
            break
        q = 0
        name, segs = (None, [])
        while q + 12 <= len(payload):
            t2 = payload[q:q + 4]
            s2 = struct.unpack_from('<Q', payload, q + 4)[0]
            sp = payload[q + 12:q + 12 + s2]
            if t2 == b'info':
                nlen = struct.unpack_from('<H', sp, 20)[0]
                name = sp[22:22 + nlen * 2].decode('utf-16-le', 'replace')
            elif t2 == b'segm':
                for i in range(0, len(sp), 28):
                    fl, off, a, b = struct.unpack_from('<IQQQ', sp, i)
                    segs.append((fl, off, a, b))
            q = q + 12 + s2
        if name:
            files.append((name, segs))
        p = p + 12 + size
    return files

def read_segment(fh, fl, off, osz, csz):
    fh.seek(off)
    data = fh.read(csz)
    if fl & 1:
        data = zlib.decompress(data)
    return data

def main():
    xp3, outdir = (sys.argv[1], sys.argv[2])
    want = set((a.lower().lstrip('.') for a in sys.argv[3:]))
    fh = open(xp3, 'rb')
    fh.seek(0, 2)
    fsize = fh.tell()
    idx = find_index(fh, fsize)
    files = parse_index(idx)
    print('files in archive:', len(files))
    n = 0
    for name, segs in files:
        ext = name.rsplit('.', 1)[-1].lower() if '.' in name else ''
        if want and ext not in want:
            continue
        buf = b''.join((read_segment(fh, *s) for s in segs))
        rel = name.replace('/', os.sep)
        if len(rel) > 150 or '$' in rel:
            import hashlib
            rel = '_marker_' + hashlib.md5(name.encode()).hexdigest()[:8] + '.txt'
        dst = os.path.join(outdir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'wb').write(buf)
        n += 1
    print('extracted:', n, '->', outdir)
if __name__ == '__main__':
    main()
