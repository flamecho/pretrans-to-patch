import struct, sys, os

def read_arc(path):
    with open(path, 'rb') as f:
        data = f.read()
    assert data[:12] == b'PackFile    ', data[:16]
    count = struct.unpack_from('<I', data, 12)[0]
    entries = []
    off = 16
    for i in range(count):
        name = data[off:off + 16].split(b'\x00')[0].decode('cp932', 'replace')
        o, s = struct.unpack_from('<II', data, off + 16)
        entries.append((name, o, s))
        off += 32
    return (data, entries, off)
if __name__ == '__main__':
    for p in sys.argv[1:]:
        data, ents, dstart = read_arc(p)
        print(f'=== {p}  count={len(ents)} data@0x{dstart:x} ===')
        for i, (n, o, s) in enumerate(ents[:20]):
            print(f'  {i:4d} {n!r:24s} off=0x{o:08x} size=0x{s:x} ({s})')
        if len(ents) > 20:
            print('  ...')
            for i, (n, o, s) in enumerate(ents[-5:]):
                print(f'  {len(ents) - 5 + i:4d} {n!r:24s} off=0x{o:08x} size=0x{s:x} ({s})')
