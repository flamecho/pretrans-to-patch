"""比较 PCSG01212(DATA.BIN / DATA_AS1-3) 与 PCSG01211(DATA.BIN) 的文本记录重叠"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, sys, hashlib, collections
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
        if d[:4] == b'CDAR' and depth < 4:
            parse_cdar(d, depth + 1, out)
        else:
            out.append(d)
    return out

def records(b):
    """返回所有合法 04 记录的 body 字符串列表"""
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
                    res.append(body)
                    i = e
                    continue
        i += 1
    return res

def entryset(path):
    d = open(path, 'rb').read()
    s = set()
    for b in parse_cdar(d):
        for r in records(b):
            s.add(hashlib.md5(r).digest())
    return s

def main():
    files = {'C12_DATA': sys.argv[1], 'AS1': sys.argv[2], 'AS2': sys.argv[3], 'AS3': sys.argv[4], 'C11_DATA': sys.argv[5]}
    sets = {k: entryset(v) for k, v in files.items()}
    for k, s in sets.items():
        print(f'{k}: uniq_text_records={len(s)}')
    print()
    as_all = sets['AS1'] | sets['AS2'] | sets['AS3']
    print(f'AS1|AS2|AS3 union = {len(as_all)}')
    print(f"AS1&AS2 = {len(sets['AS1'] & sets['AS2'])}")
    print(f"AS1&AS3 = {len(sets['AS1'] & sets['AS3'])}")
    print(f"AS2&AS3 = {len(sets['AS2'] & sets['AS3'])}")
    print()
    c12 = sets['C12_DATA']
    print(f'C12_DATA ∩ (AS1|AS2|AS3) = {len(c12 & as_all)}')
    print(f'C12_DATA - (AS1|AS2|AS3)  = {len(c12 - as_all)}   # 仅 DATA.BIN 独有')
    print(f'(AS1|AS2|AS3) - C12_DATA  = {len(as_all - c12)}   # 仅 ASx 独有')
    print()
    c11 = sets['C11_DATA']
    print(f'C11_DATA ∩ C12_DATA = {len(c11 & c12)}')
    print(f'C11_DATA - C12_DATA = {len(c11 - c12)}   # フルボイスSpecial 独有')
    print(f'C12_DATA - C11_DATA = {len(c12 - c11)}')
    print(f'C11_DATA ∩ (AS1|AS2|AS3) = {len(c11 & as_all)}')
    print(f'C11_DATA - (AS1|AS2|AS3) = {len(c11 - as_all)}')
main()
