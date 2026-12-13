"""改进版：只统计长连续日文串(>=6) + 10 04 <len> 文本指令计数"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, sys, pickle, re

class CDAR:

    def __init__(self, path):
        with open(path, 'rb') as f:
            self.d = f.read()
        data = self.d
        self.unk1, self.count, self.unk2 = struct.unpack_from('<III', data, 4)
        after = 16 + self.count * 4
        for base in (after, after + 15 & ~15):
            if base + 12 * self.count > len(data):
                continue
            ok = True
            prev = -1
            ents = []
            for i in range(self.count):
                o, ds, s = struct.unpack_from('<III', data, base + 12 * i)
                if o < prev or o > len(data) or s > len(data) or (o + s > len(data)):
                    ok = False
                    break
                prev = o
                ents.append((o, ds, s))
            if ok:
                self.entries = ents
                self.base = base
                break

    def raw(self, i):
        o, ds, s = self.entries[i]
        return self.d[o:o + s]

    def data(self, i, maxfull=16000000):
        o, ds, s = self.entries[i]
        blob = self.raw(i)
        if len(blob) >= 2 and blob[0] == 120:
            try:
                if ds <= maxfull:
                    return zlib.decompress(blob)
                return zlib.decompressobj().decompress(blob, 8000000)
            except Exception:
                try:
                    return zlib.decompressobj().decompress(blob, 8000000)
                except Exception:
                    pass
        return blob[:min(len(blob), 8000000)] if ds > maxfull else blob

def valid_pair(b1, b2):
    return (129 <= b1 <= 159 or 224 <= b1 <= 252) and (64 <= b2 <= 126 or 128 <= b2 <= 252) and (b2 != 127)

def is_jp(ch):
    o = ord(ch)
    return 12352 <= o <= 12543 or 19968 <= o <= 40959 or 12288 <= o <= 12351 or (65281 <= o <= 65376) or (ch in '、。「」『』…‥')

def scan(d):
    """返回: (长串总字数, 长串数, 最长, 10-04指令数)"""
    long_total = 0
    runs = 0
    best = 0
    cur = 0
    i = 0
    L = len(d)
    while i < L - 1:
        b = d[i]
        if valid_pair(b, d[i + 1]):
            try:
                ch = d[i:i + 2].decode('cp932')
            except Exception:
                ch = None
            if ch and len(ch) == 1 and is_jp(ch):
                cur += 1
                i += 2
                continue
        if b in (10,) and cur >= 4:
            i += 1
            continue
        if cur >= 6:
            long_total += cur
            runs += 1
            best = max(best, cur)
        cur = 0
        i += 1
    if cur >= 6:
        long_total += cur
        runs += 1
        best = max(best, cur)
    n1004 = 0
    j = 0
    while j < L - 5:
        if d[j] == 16 and d[j + 1] == 4:
            n1004 += 1
            j += 2
        else:
            j += 1
    return (long_total, runs, best, n1004)
for name in sys.argv[1:]:
    c = CDAR(name)
    rows = []
    for i in range(c.count):
        d = c.data(i)
        lt, r, b, n = scan(d)
        rows.append(dict(idx=i, dec=len(d), lt=lt, runs=r, best=b, n1004=n, head=d[:12]))
    out = name.split('/')[-1] + '.t2.pkl'
    with open(out, 'wb') as f:
        pickle.dump(rows, f)
    rows.sort(key=lambda r: -r['lt'])
    print(f'== {name} == {c.count} entries. top 30 by long-run chars:')
    for r in rows[:30]:
        print(f"  e{r['idx']:5d}: dec={r['dec']:9d} longchars={r['lt']:7d} runs={r['runs']:5d} best={r['best']:4d} n1004={r['n1004']:6d} head={r['head'][:8].hex()}")
