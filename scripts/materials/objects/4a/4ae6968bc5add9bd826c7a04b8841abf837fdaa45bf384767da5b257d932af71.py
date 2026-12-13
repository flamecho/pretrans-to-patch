raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys

def lzss(data, N, F, TH, init, inv, limit):
    buf = bytearray([init]) * N
    r = N - F
    out = bytearray()
    i = 0
    n = len(data)
    while i < n and len(out) < limit:
        flags = data[i]
        i += 1
        flags = ~flags & 255 if inv else flags
        for b in range(8):
            if i >= n:
                return bytes(out)
            if flags & 1 << b:
                c = data[i]
                i += 1
                out.append(c)
                buf[r] = c
                r = r + 1 & N - 1
            else:
                if i + 1 >= n:
                    return bytes(out)
                b1 = data[i]
                b2 = data[i + 1]
                i += 2
                pos = (b1 | (b2 & 240) << 4) & N - 1
                ln = (b2 & 15) + TH
                for k in range(ln):
                    c = buf[pos + k & N - 1]
                    out.append(c)
                    buf[r] = c
                    r = r + 1 & N - 1
    return bytes(out)

def kana(b):
    return sum((1 for i in range(len(b) - 1) if b[i] == 130 and 160 <= b[i + 1] <= 241))
for fn in ['dec/PCSG00491/USRDIR/pr.bin', 'dec/PCSG00491/USRDIR/lt.bin']:
    d = open(fn, 'rb').read()
    best = []
    for off in range(0, 16384):
        for inv in (0, 1):
            try:
                o = lzss(d[off:off + 32768], 4096, 18, 3, 32, inv, 4096)
            except Exception:
                continue
            k = kana(o)
            if k > 10:
                best.append((k, off, inv))
    best.sort(reverse=True)
    print(fn, 'hits', best[:10], flush=True)
print('DONE')
