"""Corda3 probe: locate glossary entries / variable table / name slots."""
import struct, zlib, re, sys, collections, hashlib
ZMAGIC = (b'x\x9c', b'x\x01', b'x\xda')

def parse_cdar_bytes(data, label, depth=0):
    if data[:4] != b'CDAR':
        return
    unk1, count, unk2 = struct.unpack_from('<III', data, 4)
    base = 16 + count * 4
    for i in range(count):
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
        lab = f'{label}#{i:05d}'
        if d[:4] == b'CDAR' and depth < 4:
            yield from parse_cdar_bytes(d, lab, depth + 1)
        else:
            yield (lab, d)

def load(path):
    return parse_cdar_bytes(open(path, 'rb').read(), 'root')
if __name__ == '__main__':
    mode = sys.argv[1]
    path = sys.argv[2] if len(sys.argv) > 2 else 'dec/DATA.BIN'
    entries = []
    seen = set()
    for lab, b in load(path):
        h = hashlib.md5(b).digest()
        if h in seen:
            continue
        seen.add(h)
        entries.append((lab, b))
    print('unique entries', len(entries))
    if mode == 'find':
        kw = sys.argv[3]
        kb = kw.encode('cp932')
        for lab, b in entries:
            c = b.count(kb)
            if c:
                print(f'  {lab} size={len(b)} hits={c}')
    elif mode == 'dump':
        target = sys.argv[3]
        off = int(sys.argv[4]) if len(sys.argv) > 4 else 0
        ln = int(sys.argv[5]) if len(sys.argv) > 5 else 4608
        for lab, b in entries:
            if target in lab:
                print('LABEL', lab, 'size', len(b))
                seg = b[max(0, off):off + ln]
                print(seg.decode('cp932', errors='replace'))
                print('==== hex ====')
                print(seg.hex())
                break
    elif mode == 'gloss':
        PB = '（'.encode('cp932')
        for lab, b in entries:
            n = b.count(PB)
            if n >= 5:
                print(f'  {lab} size={len(b)} paren={n}')
