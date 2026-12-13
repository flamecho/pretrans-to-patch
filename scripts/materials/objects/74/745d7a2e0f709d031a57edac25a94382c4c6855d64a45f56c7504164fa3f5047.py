"""List PSARC entries (names only)."""
import sys, os, struct, zlib

def parse_names(blob):
    names, cur = ([], bytearray())
    for b in blob:
        if b in (0, 10):
            names.append(cur.decode('utf-8', 'replace'))
            cur = bytearray()
        else:
            cur.append(b)
    if cur:
        names.append(cur.decode('utf-8', 'replace'))
    return names

def decompress_entry(data, blocks, first_index, block_size, out_size):
    nblocks = (out_size + block_size - 1) // block_size
    out = bytearray()
    for k in range(nblocks):
        off, size = blocks[first_index + k]
        raw = data[off:off + size]
        if len(raw) >= 2 and raw[0] == 120 and (raw[1] in (218, 156, 1)):
            out += zlib.decompress(raw)
        else:
            out += raw
    return bytes(out[:out_size])

def main(path):
    data = open(path, 'rb').read()
    comp = data[8:12]
    tocSize, tocEntrySize, tocEntryCount, blockSize, flags = struct.unpack('>IIIII', data[12:32])
    print(f'== {os.path.basename(path)} comp={comp} tocSize={tocSize} entrySize={tocEntrySize} count={tocEntryCount} blockSize={blockSize} flags={flags} size={len(data)}')
    off = 32
    entries = []
    for i in range(tocEntryCount):
        first_block = struct.unpack('>i', data[off + 16:off + 20])[0]
        us = int.from_bytes(data[off + 20:off + 25], 'big')
        uo = int.from_bytes(data[off + 25:off + 30], 'big')
        entries.append((first_block, us, uo))
        off += tocEntrySize
    blockCount = (tocSize - off) // 2
    sizes = struct.unpack('>%dH' % blockCount, data[off:off + blockCount * 2])
    boff = tocSize
    blocks = []
    for s in sizes:
        sz = blockSize if s == 0 else s
        blocks.append((boff, sz))
        boff += sz
    fb, us, uo = entries[0]
    names = parse_names(decompress_entry(data, blocks, fb, blockSize, us))
    for i, n in enumerate(names):
        if i + 1 < len(entries):
            _, us2, _ = entries[i + 1]
            print(f'  {n}\t{us2}')
if __name__ == '__main__':
    for p in sys.argv[1:]:
        main(p)
