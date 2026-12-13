"""只统计「字段起始」记录（h8[0]==0x40000000 或 node 型），按 h8[1] 归类。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, glob, os, collections
A4 = lambda n: n + 3 & ~3

def scan(path):
    d = open(path, 'rb').read()
    n = len(d)
    out = []
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 65536 and L % 4 == 0 and (i + 4 + L <= n):
            raw = d[i + 4:i + 4 + L]
            t = raw.rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    h8 = struct.unpack_from('<8I', d, i - 32) if i >= 32 else None
                    node = None
                    if i >= 24:
                        h = struct.unpack_from('<6I', d, i - 24)
                        if h[0] == 1 and h[1] == 4 and (h[3] == 0) and (h[5] == 1):
                            node = h[2]
                    out.append((i, L, s, h8, node))
        i += 4
    return out
files = sorted(glob.glob(os.path.join(sys.argv[1], '*.DAT')))
hist = collections.defaultdict(list)
nodetype = collections.Counter()
for f in files:
    for i, L, s, h8, node in scan(f):
        if node is not None:
            nodetype[h8[1] if h8 else None] += 1
            hist['NODE', h8[1] if h8 else None].append(s)
            continue
        if h8 and h8[0] == 1073741824:
            hist[h8[1]].append(s)
for k in sorted(hist, key=lambda x: -len(hist[x])):
    lst = hist[k]
    if isinstance(k, tuple):
        print('=== NODE h8[1]=%s (%d) ===' % (k[1], len(lst)))
    else:
        print('=== h8[1]=%#x (%d) ===' % (k, len(lst)))
    for s in lst[:5]:
        print('     %r' % s)
    print()
