"""精确 hex dump: 16 字节/行, 右侧对已解码文本给出字符, 00 高亮"""
import struct, sys, os, io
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

def tag(e, i):
    ch = sjis(e[i], e[i + 1]) if i + 1 < len(e) else None
    if ch:
        return (2, ch)
    if e[i] in KANA:
        try:
            return (1, bytes([130, e[i]]).decode('cp932'))
        except Exception:
            pass
    return (0, None)
if __name__ == '__main__':
    base = sys.argv[1]
    idx = int(sys.argv[2])
    start = int(sys.argv[3], 0) if len(sys.argv) > 3 else 0
    lim = int(sys.argv[4], 0) if len(sys.argv) > 4 else 512
    d = open(os.path.join(base, 'event.enc'), 'rb').read()
    cnt = struct.unpack('<I', d[0:4])[0]
    o = 16 + idx * 12
    a, b, c = struct.unpack('<III', d[o:o + 12])
    size = a & 2147483647
    e = d[c:c + size]
    end = min(start + lim, len(e))
    out = io.StringIO()
    i = start
    while i < end:
        row = []
        txt = []
        j = i
        while j < min(i + 16, end):
            n, ch = tag(e, j)
            if n == 0:
                n = 1
                ch = None
            row.append(e[j:j + n].hex().ljust(4) if n == 2 else '%02x' % e[j])
            txt.append(ch if ch else '\x00' if e[j] == 0 else '·')
            j += n
        out.write('%06x | %s | %s\n' % (i, ''.join(row).ljust(16 * 4), ''.join(txt)))
        i = j
    sys.stdout.write(out.getvalue())
