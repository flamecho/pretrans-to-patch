"""PSARC(PSAR) 扫描/按需解出：只解名字匹配 filter 的条目。"""
import os, sys, struct, zlib

def parse(path):
    data = open(path, 'rb').read()
    tocSize, tocEntrySize, count, blockSize, flags = struct.unpack('>IIIII', data[12:32])
    off = 32
    entries = []
    for i in range(count):
        fb = struct.unpack('>i', data[off + 16:off + 20])[0]
        us = int.from_bytes(data[off + 20:off + 25], 'big')
        uo = int.from_bytes(data[off + 25:off + 30], 'big')
        entries.append((fb, us, uo))
        off += tocEntrySize
    blockCount = (tocSize - off) // 2
    sizes = struct.unpack('>%dH' % blockCount, data[off:off + blockCount * 2])
    best = None
    for za in (blockSize, 0):
        boff = tocSize
        blocks = []
        for s in sizes:
            sz = blockSize if s == 0 and za == blockSize else s
            blocks.append((boff, sz))
            boff += sz
        m = sum((1 for fb, us, uo in entries if blocks[fb][0] == uo))
        if best is None or m > best[0]:
            best = (m, blocks, boff)
    match, blocks, dataEnd = best
    return (data, blocks, blockSize, entries, count)

def entries_names(data, blocks, blockSize, entries):
    fb, us, uo = entries[0]
    raw = b''
    n = (us + blockSize - 1) // blockSize
    for k in range(n):
        o, s = blocks[fb + k]
        b = data[o:o + s]
        raw += zlib.decompress(b) if b[:1] == b'x' else b
    raw = raw[:us]
    names, cur = ([], bytearray())
    for c in raw:
        if c in (0, 10):
            names.append(cur.decode('utf-8', 'replace'))
            cur = bytearray()
        else:
            cur.append(c)
    if cur:
        names.append(cur.decode('utf-8', 'replace'))
    return names

def extract(data, blocks, blockSize, entry, us):
    fb, _, _ = entry
    out = bytearray()
    n = (us + blockSize - 1) // blockSize
    for k in range(n):
        o, s = blocks[fb + k]
        b = data[o:o + s]
        out += zlib.decompress(b) if b[:1] == b'x' else b
    return bytes(out[:us])

def main(path, outdir=None, prefix=''):
    data, blocks, blockSize, entries, count = parse(path)
    names = entries_names(data, blocks, blockSize, entries)
    hits = []
    for i in range(1, count):
        nm = names[i - 1] if i - 1 < len(names) else ''
        if not nm.startswith(prefix):
            continue
        fb, us, uo = entries[i]
        hits.append((nm, us))
        if outdir:
            dst = os.path.join(outdir, nm.replace('\\', '/').lstrip('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, 'wb').write(extract(data, blocks, blockSize, entries[i], us))
    print(f'{os.path.basename(path)}: entries={count - 1} hits={len(hits)}')
    if not outdir:
        dirs = {}
        for nm, us in hits:
            d = nm.rsplit('/', 1)[0] if '/' in nm else '.'
            dirs[d] = dirs.get(d, 0) + 1
        print('  dirs:', dict(sorted(dirs.items())[:10]))
    return hits
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != '-' else None, sys.argv[3] if len(sys.argv) > 3 else '')
