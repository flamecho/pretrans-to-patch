"""快速转储: 按 CDAR 条目顺序输出文本记录, 供人工检视"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, sys, re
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

def decode(body):
    out = []
    i, n = (0, len(body))
    while i < n:
        c = body[i]
        if c == 27:
            i += 2
            continue
        if c < 32:
            out.append(chr(c))
            i += 1
            continue
        if 129 <= c <= 159 or 224 <= c <= 252:
            out.append(body[i:i + 2].decode('cp932', 'replace'))
            i += 2
        else:
            out.append(chr(c))
            i += 1
    return ''.join(out)

def recs(b):
    n = len(b)
    i = 0
    res = []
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
                    res.append(decode(body))
                    i = e
                    continue
        i += 1
    return res
path = sys.argv[1]
lim = int(sys.argv[2]) if len(sys.argv) > 2 else 60
d = open(path, 'rb').read()
leaves = parse_cdar(d)
for lab, b in leaves:
    rs = recs(b)
    if rs:
        print(f'--- entry {lab} ({len(rs)} recs) ---')
        for t in rs[:8]:
            print('   ', t.replace('\n', '⏎')[:80])
        lim -= 1
        if lim <= 0:
            break
