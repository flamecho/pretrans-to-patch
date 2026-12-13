"""统计 STCM2L 记录头部字段的取值分布，用于推断字段语义。"""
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
                    out.append((i, L, s, h8))
        i += 4
    return out
files = sorted(glob.glob(os.path.join(sys.argv[1], '*.DAT')))
field = int(sys.argv[2]) if len(sys.argv) > 2 else 1
hist = collections.defaultdict(list)
for f in files:
    for i, L, s, h8 in scan(f):
        if h8 is None:
            continue
        hist[h8[field]].append(s)
for k in sorted(hist, key=lambda x: -len(hist[x])):
    lst = hist[k]
    print('=== h8[%d] = %#x (%d) ===' % (field, k, len(lst)))
    for s in lst[:6]:
        print('     %r' % s)
