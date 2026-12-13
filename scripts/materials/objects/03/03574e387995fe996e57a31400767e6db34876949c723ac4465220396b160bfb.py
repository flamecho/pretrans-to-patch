"""稳妥提取: SJIS(R1) + R2, 按 00 分段; 不做填充。用于评估。"""
import struct, sys

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o in (8230, 12288, 8213, 8216, 8217, 8220, 8221))

def tokenize(d):
    i = 0
    out = []
    while i < len(d):
        c = d[i]
        if c == 0:
            out.append((2, None))
            i += 1
            continue
        if islead(c) and i + 1 < len(d) and istrail(d[i + 1]):
            t = d[i + 1]
            if c == 130 and 64 <= t <= 145:
                try:
                    out.append((1, bytes([130, t + 96]).decode('cp932')))
                    i += 2
                    continue
                except:
                    pass
            try:
                out.append((1, d[i:i + 2].decode('cp932')))
                i += 2
                continue
            except:
                pass
        out.append((0, c))
        i += 1
    return out

def render(d):
    toks = tokenize(d)
    segs = []
    cur = []
    for k, v in toks:
        if k == 2:
            if cur:
                segs.append(cur)
                cur = []
        else:
            cur.append((k, v))
    if cur:
        segs.append(cur)
    lines = []
    for seg in segs:
        t = ''.join((v for k, v in seg if k == 1))
        jp = sum((1 for ch in t if isjp(ch)))
        if len(t) >= 1 and (not t or jp / len(t) >= 0.5):
            s = t.strip()
            if s:
                lines.append(s)
    return lines

def load(path):
    blob = open(path, 'rb').read()
    n = struct.unpack('<I', blob[:4])[0]
    ents = []
    for k in range(n):
        A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
        sz = A & 2147483647
        if C and 40 <= sz <= len(blob):
            ents.append((k, C, sz))
    return (blob, ents)
if __name__ == '__main__':
    blob, ents = load('out1/event.enc')
    all_lines = []
    for k, C, sz in ents:
        all_lines += render(blob[C:C + sz])
    print('总行 %d, 总字 %d' % (len(all_lines), sum(map(len, all_lines))))
    print('--- 前 70 行 ---')
    for x in all_lines[:70]:
        print('  ', x)
    print('--- 中段 2000-2060 ---')
    for x in all_lines[2000:2060]:
        print('  ', x)
