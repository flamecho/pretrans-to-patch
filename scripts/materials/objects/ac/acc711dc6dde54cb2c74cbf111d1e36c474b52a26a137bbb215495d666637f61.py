"""探针: 分析 PCSG01212 四个 DATA*.BIN 的 CDAR v4 结构与文本记录分布"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, sys, collections, hashlib
ZMAGIC = (b'x\x9c', b'x\x01', b'x\xda')

def parse_cdar(data, depth=0, out=None):
    if out is None:
        out = []
    if data[:4] != b'CDAR':
        return out
    ver, count, h = struct.unpack_from('<III', data, 4)
    base = 16 + count * 4
    bad = 0
    for i in range(count):
        if base + 12 * i + 12 > len(data):
            bad += 1
            continue
        o, ds, sz = struct.unpack_from('<III', data, base + 12 * i)
        if sz == 0 or o + sz > len(data):
            bad += 1
            continue
        raw = data[o:o + sz]
        if raw[:2] in ZMAGIC:
            try:
                d = zlib.decompress(raw)
            except Exception:
                d = raw
        else:
            d = raw
        if d[:4] == b'CDAR' and depth < 4:
            parse_cdar(d, depth + 1, out)
        else:
            out.append((i, depth, d))
    return out

def count_records(b):
    n = len(b)
    i = 0
    cnt = 0
    while True:
        i = b.find(b'\x04', i)
        if i < 0 or i >= n - 3:
            break
        ln = struct.unpack_from('<H', b, i + 1)[0]
        if 2 <= ln <= 4000:
            e = i + 3 + ln
            if e <= n and b[e - 1] == 0 and (b'\x00' not in b[i + 3:e - 1]):
                body = b[i + 3:e - 1]
                if all((x >= 32 or x in (9, 10, 27) for x in body)):
                    cnt += 1
                    i = e
                    continue
        i += 1
    return cnt

def main():
    for path in sys.argv[1:]:
        d = open(path, 'rb').read()
        ver, count, h = struct.unpack_from('<III', d, 4)
        leaves = parse_cdar(d)
        seen = {}
        uniq = []
        for idx, dep, b in leaves:
            m = hashlib.md5(b).digest()
            if m in seen:
                continue
            seen[m] = 1
            uniq.append((idx, dep, b))
        nrec_total = 0
        recson = 0
        for idx, dep, b in uniq:
            c = count_records(b)
            if c:
                recson += 1
            nrec_total += c
        print(f'=== {path}')
        print(f'  ver={ver} count={count} leaves={len(leaves)} uniq={len(uniq)} entries_with_records={recson} total_records={nrec_total}')
        stats = sorted(((count_records(b), idx, dep, len(b)) for idx, dep, b in uniq), reverse=True)[:12]
        for c, idx, dep, sz in stats:
            print(f'    entry#{idx:05d} d{dep} size={sz} recs={c}')
main()
