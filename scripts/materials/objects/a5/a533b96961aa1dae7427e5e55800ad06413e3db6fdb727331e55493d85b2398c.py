from pathlib import Path
import json, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import *
import lz4.block

def memory(nso):
    flags, = struct.unpack_from('<I', nso, 12)
    out = bytearray()
    for i, p in enumerate((16, 32, 48)):
        off, addr, size = struct.unpack_from('<III', nso, p)
        cs, = struct.unpack_from('<I', nso, 96 + 4 * i)
        raw = nso[off:off + (cs if flags & 1 << i else size)]
        if flags & 1 << i:
            raw = lz4.block.decompress(raw, uncompressed_size=size)
        assert len(raw) == size
        if len(out) < addr:
            out.extend(bytes(addr - len(out)))
        out[addr:addr + size] = raw
    return out

def main():
    meta = (ROOT / 'romfs_v102/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    h = struct.unpack_from('<95I', meta)
    names = meta[h[8]:h[8] + h[9]]
    print('names', names[:100])
    methods = meta[h[17]:h[17] + h[18]]
    types = meta[h[59]:h[59] + h[60]]
    for j in range(8):
        raw = methods[j * 30:j * 30 + 30]
        print('m', j, raw.hex(), [struct.unpack_from('<I', raw, p)[0] for p in range(0, 24, 4)], struct.unpack_from('<3H', raw, 24))
    for j in range(4):
        raw = types[j * 76:j * 76 + 76]
        print('t', j, list(struct.unpack('<19I', raw)))
    mem = memory((ROOT / 'source_cache/main_v102').read_bytes())
    (ROOT / 'native_ui/main.mem').write_bytes(mem)
    print('mem', len(mem))
    for idx in (9885, 9900, 9926):
        cand = []
        for low in (2684354561 + idx * 2, 2684354560 + idx * 2):
            needle = struct.pack('<Q', low)
            pos = mem.find(needle)
            while pos != -1:
                cand.append(pos)
                pos = mem.find(needle, pos + 1)
        print('str', idx, 'storage', [hex(x) for x in cand])
    (ROOT / 'native_ui/header_sections.json').write_text(json.dumps([dict(index=(i - 2) // 3, offset=h[i], bytes=h[i + 1], count=h[i + 2], itemsize=h[i + 1] / h[i + 2] if h[i + 2] else None) for i in range(2, 95, 3)], indent=2), encoding='utf8')
if __name__ == '__main__':
    main()
