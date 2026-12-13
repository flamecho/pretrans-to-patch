"""完整反汇编一个 entry: 逐字节标注 文本/指令, 带偏移"""
import struct, sys, os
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

def dis(e, start=0, end=None):
    """返回 [(kind, off, raw, repr)] kind: T=文本 I=指令 U=未定"""
    if end is None:
        end = len(e)
    n = end
    i = start
    out = []
    while i < n:
        ch = sjis(e[i], e[i + 1]) if i + 1 < n else None
        if ch:
            out.append(('T', i, bytes(e[i:i + 2]), ch))
            i += 2
            continue
        if e[i] in KANA:
            try:
                k = bytes([130, e[i]]).decode('cp932')
                out.append(('k', i, bytes([e[i]]), k))
                i += 1
                continue
            except Exception:
                pass
        out.append(('I', i, bytes([e[i]]), None))
        i += 1
    return out

def pretty(items, width=16):
    lines = []
    cur = []
    curoff = None
    for kind, off, raw, rep in items:
        cur.append((kind, off, raw, rep))
        if curoff is None:
            curoff = off
        if len(cur) >= width:
            lines.append(fmt(cur))
            cur = []
    if cur:
        lines.append(fmt(cur))
    return '\n'.join(lines)

def fmt(cur):
    off0 = cur[0][1]
    hx = ' '.join((r.hex().ljust(4) if len(r) == 2 else r.hex() for k, o, r, p in cur))
    tx = ''
    for kind, off, raw, rep in cur:
        tx += rep if rep else '.'
    return '%06x  %s\n%6s  %s' % (off0, hx.ljust(16 * 5), '', tx)
if __name__ == '__main__':
    base = sys.argv[1]
    idx = int(sys.argv[2])
    start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    lim = int(sys.argv[4]) if len(sys.argv) > 4 else 800
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    o = 16 + idx * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    size = a & 2147483647
    e = d[c:c + size]
    print('entry %d size=%d' % (idx, size))
    print(pretty(dis(e, start, min(start + lim, len(e)))))
