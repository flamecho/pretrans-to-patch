raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import re, sys, os

def decode_runs(d, minjp=4):
    runs = []
    i = 0
    n = len(d)
    cur = bytearray()
    start = 0
    while i < n:
        b = d[i]
        if b == 13 or b == 10:
            cur.append(b)
            i += 1
            continue
        if 32 <= b <= 126:
            cur.append(b)
            i += 1
            continue
        if 161 <= b <= 223:
            cur.append(b)
            i += 1
            continue
        if (129 <= b <= 159 or 224 <= b <= 252) and i + 1 < n and (64 <= d[i + 1] <= 252) and (d[i + 1] != 127):
            cur += d[i:i + 2]
            i += 2
            continue
        if cur:
            runs.append((start, bytes(cur)))
            cur = bytearray()
        i += 1
    if cur:
        runs.append((start, bytes(cur)))
    out = []
    for off, b in runs:
        t = b.decode('cp932', 'ignore')
        jp = len(re.findall('[\\u3040-\\u30ff\\u4e00-\\u9fff]', t))
        if jp >= minjp:
            out.append((off, t))
    return out
for p in sys.argv[1:]:
    d = open(p, 'rb').read()
    rs = decode_runs(d)
    rs = [r for r in rs if 'Director 8' not in r[1] and (not r[1].lstrip().startswith(';'))]
    print('====', os.path.basename(p), len(d), 'runs', len(rs))
    for off, t in rs[:int(sys.argv[-1]) if sys.argv[-1].isdigit() else 10]:
        print('  ', hex(off), repr(t[:100]))
