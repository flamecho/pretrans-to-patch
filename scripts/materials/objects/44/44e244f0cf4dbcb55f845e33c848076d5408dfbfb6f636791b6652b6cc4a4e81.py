"""对齐求解 gap(1字节)码表:
在 token 流中, gap 块夹在文本段之间. 先看 gap 块的长度分布与内容,
再尝试用 [前缀]+gap+[后缀] 已知短语对齐出 字节->字符 约束."""
import struct, sys, collections
LEAD = lambda c: 129 <= c <= 159 or 224 <= c <= 252
TRAIL = lambda c: 64 <= c <= 126 or 128 <= c <= 252
KANA_OPS = {2, 6, 9, 10, 14}

def decode_events(data):
    out = []
    i, n = (0, len(data))
    while i < n:
        c = data[i]
        if i + 1 < n and LEAD(c):
            t = data[i + 1]
            if TRAIL(t):
                if c == 130 and 64 <= t <= 145:
                    try:
                        out.append((1, bytes([130, t + 96]).decode('cp932'), i, i + 2))
                        i += 2
                        continue
                    except Exception:
                        pass
                try:
                    out.append((1, data[i:i + 2].decode('cp932'), i, i + 2))
                    i += 2
                    continue
                except Exception:
                    pass
        if c in KANA_OPS and i + 1 < n and (161 <= data[i + 1] <= 223):
            try:
                out.append((1, bytes([130, data[i + 1]]).decode('cp932'), i, i + 2))
                i += 2
                continue
            except Exception:
                pass
        out.append((0, None, i, i + 1))
        i += 1
    return out

def load_entries(blob):
    cnt = struct.unpack('<I', blob[0:4])[0]
    ents = []
    for k in range(cnt):
        off = 16 + k * 12
        if off + 12 > len(blob):
            break
        sz, sz2, o = struct.unpack('<III', blob[off:off + 12])
        sz &= 2147483647
        if sz < 40:
            continue
        ents.append((o, sz, sz2))
    return ents

def main(blob_path, limit=None):
    blob = open(blob_path, 'rb').read()
    ents = load_entries(blob)
    print('entries', len(ents))
    gaplens = collections.Counter()
    gapbytes = collections.Counter()
    nblk = 0
    for o, sz, sz2 in ents[:limit]:
        data = blob[o:o + sz]
        toks = decode_events(data)
        i = 0
        while i < len(toks):
            if toks[i][0] == 0:
                j = i
                while j < len(toks) and toks[j][0] == 0:
                    j += 1
                blk = data[toks[i][2]:toks[j - 1][3]]
                if i > 0 and j < len(toks) and (toks[i - 1][0] == 1) and (toks[j][0] == 1):
                    nblk += 1
                    gaplens[len(blk)] += 1
                    for b in blk:
                        gapbytes[b] += 1
                i = j
            else:
                i += 1
    print('bounded gap blocks', nblk)
    print('len dist (top20):', gaplens.most_common(20))
    print('byte dist (top30):', [(hex(b), c) for b, c in gapbytes.most_common(30)])
if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None)
