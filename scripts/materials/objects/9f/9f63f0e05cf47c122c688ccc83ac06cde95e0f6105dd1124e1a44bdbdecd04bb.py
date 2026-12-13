"""收集"两个长文本段之间"的指令串, 统计其模式 (找消息分隔指令)"""
import struct, sys, os, collections
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
KANA = set((b for b in range(160, 224) if b & 15 not in (12, 13)))

def sjis(a, b):
    if not LEAD(a):
        return None
    if not (64 <= b <= 252 and b != 127):
        return None
    try:
        ch = bytes([a, b]).decode('cp932')
        return ch if ch else None
    except Exception:
        return None

def runs(e):
    n = len(e)
    out = []
    i = 0
    while i < n:
        ch = sjis(e[i], e[i + 1]) if i + 1 < n else None
        if ch:
            j = i
            s = [ch]
            i += 2
            while i < n:
                c2 = sjis(e[i], e[i + 1]) if i + 1 < n else None
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except Exception:
                        pass
                break
            out.append((j, i, ''.join(s)))
        elif e[i] in KANA:
            try:
                k = bytes([130, e[i]]).decode('cp932')
            except Exception:
                k = None
            if not k:
                i += 1
                continue
            j = i
            s = [k]
            i += 1
            while i < n:
                c2 = sjis(e[i], e[i + 1]) if i + 1 < n else None
                if c2:
                    s.append(c2)
                    i += 2
                    continue
                if e[i] in KANA:
                    try:
                        s.append(bytes([130, e[i]]).decode('cp932'))
                        i += 1
                        continue
                    except Exception:
                        pass
                break
            out.append((j, i, ''.join(s)))
        else:
            i += 1
    return out
if __name__ == '__main__':
    base = sys.argv[1]
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    gaps = []
    for i in range(cnt):
        o = 16 + i * 12
        a, b, c = struct.unpack('<III', d[o:o + 12])
        size = a & 2147483647
        if size < 24:
            continue
        e = d[c:c + size]
        R = [x for x in runs(e) if len(x[2]) >= 5]
        for k in range(1, len(R)):
            g = e[R[k - 1][1]:R[k][0]]
            if len(g) <= 40:
                gaps.append(g)
    print('gap 总数', len(gaps))
    L = collections.Counter((len(g) for g in gaps))
    print('-- 长度分布 top20 --')
    for n, c in L.most_common(20):
        print('   len=%2d %d' % (n, c))
    print('\n-- 最常见的完整 gap 串 top30 --')
    for g, c in collections.Counter(gaps).most_common(30):
        print('   %-40s %d' % (g.hex(), c))
    print('\n-- 短 gap (<=10) 的常见串 top30 --')
    for g, c in collections.Counter((x for x in gaps if len(x) <= 10)).most_common(30):
        print('   %-24s %d' % (g.hex(), c))
    print('\n-- 长 gap (>=14) 的 后6字节 top20 --')
    for g, c in collections.Counter((x[-6:].hex() for x in gaps if len(x) >= 14)).most_common(20):
        print('   %-14s %d' % (g, c))
    print('\n-- 长 gap (>=14) 的 前6字节 top20 --')
    for g, c in collections.Counter((x[:6].hex() for x in gaps if len(x) >= 14)).most_common(20):
        print('   %-14s %d' % (g, c))
