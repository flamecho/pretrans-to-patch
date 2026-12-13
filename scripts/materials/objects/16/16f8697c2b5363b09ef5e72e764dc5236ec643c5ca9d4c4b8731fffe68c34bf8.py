"""hexdump 指定 CDAR 条目的原始字节 + 尝试定位文本"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, sys
ZMAGIC = (b'x\x9c', b'x\x01', b'x\xda')

def parse_cdar(data, depth=0, out=None):
    if out is None:
        out = []
    if data[:4] != b'CDAR':
        return out
    ver, count, h = struct.unpack_from('<III', data, 4)
    base = 16 + count * 4
    for i in range(count):
        if base + 12 * i + 12 > len(data):
            continue
        o, ds, sz = struct.unpack_from('<III', data, base + 12 * i)
        if sz == 0 or o + sz > len(data):
            continue
        raw = data[o:o + sz]
        if raw[:2] in ZMAGIC:
            try:
                d = zlib.decompress(raw)
            except Exception:
                d = raw
        else:
            d = raw
        lab = f'{depth}.{i}'
        if d[:4] == b'CDAR' and depth < 4:
            parse_cdar(d, depth + 1, out)
        else:
            out.append((lab, d))
    return out
path = sys.argv[1]
want = sys.argv[2]
nbytes = int(sys.argv[3]) if len(sys.argv) > 3 else 256
d = open(path, 'rb').read()
for lab, b in parse_cdar(d):
    if lab == want:
        print(f'--- entry {lab} len={len(b)} ---')
        for off in range(0, min(len(b), nbytes), 16):
            chunk = b[off:off + 16]
            hx = ' '.join((f'{x:02x}' for x in chunk))
            asc = ''.join((chr(x) if 32 <= x < 127 else '.' for x in chunk))
            print(f'{off:06x}  {hx:<48} {asc}')
        break
