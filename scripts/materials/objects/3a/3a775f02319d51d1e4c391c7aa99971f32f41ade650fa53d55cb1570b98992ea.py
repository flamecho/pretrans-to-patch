import os, glob, sys

def sjis_texts(b, minrun=6):
    """Find runs of plausible cp932 text (using a byte-width walker)."""
    out = []
    i = 0
    n = len(b)
    cur = bytearray()
    start = None
    while i < n:
        c = b[i]
        if 129 <= c <= 159 or 224 <= c <= 252:
            if i + 1 < n and 64 <= b[i + 1] <= 252 and (b[i + 1] != 127):
                pair = b[i:i + 2]
                try:
                    ch = pair.decode('cp932')
                    cur += pair
                    if start is None:
                        start = i
                    i += 2
                    continue
                except Exception:
                    pass
        elif 32 <= c <= 126:
            cur.append(c)
            i += 1
            if start is None:
                start = i - 1
            continue
        if len(cur) >= minrun:
            out.append((start, cur.decode('cp932', 'replace')))
        cur = bytearray()
        start = None
        i += 1
    if len(cur) >= minrun:
        out.append((start, cur.decode('cp932', 'replace')))
    return out

def jp_ratio(s):
    if not s:
        return 0
    jp = sum((1 for c in s if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    return jp / len(s)
if __name__ == '__main__':
    tot = 0
    for d in sys.argv[1:]:
        for f in sorted(glob.glob(os.path.join(d, '**', '*'), recursive=True)):
            if not os.path.isfile(f):
                continue
            b = open(f, 'rb').read()
            hits = [(o, s) for o, s in sjis_texts(b) if jp_ratio(s) >= 0.6 and len(s) >= 6]
            if hits:
                tot += len(hits)
                print('%-30s %5d hits  e.g. %r' % (os.path.relpath(f), len(hits), hits[0][1][:40]))
    print('TOTAL', tot)
