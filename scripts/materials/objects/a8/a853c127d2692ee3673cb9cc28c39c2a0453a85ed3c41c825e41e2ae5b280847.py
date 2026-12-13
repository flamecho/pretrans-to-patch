raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, sys, pickle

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

    def peek(self, i, maxout=2000000):
        blob = self.raw(i)
        if len(blob) >= 2 and blob[0] == 120:
            try:
                dob = zlib.decompressobj()
                out = dob.decompress(blob, maxout)
                return out
            except Exception:
                pass
        return blob[:maxout]

def kanji_score(data, cap=2000000):
    d = data[:cap]
    n = 0
    i = 0
    runs = 0
    best = 0
    cur = 0
    L = len(d)
    while i < L - 1:
        b = d[i]
        if 136 <= b <= 159 or 224 <= b <= 234:
            t = d[i + 1]
            if 64 <= t <= 126 or 128 <= t <= 252:
                n += 1
                cur += 1
                i += 2
                continue
        if cur >= 3:
            runs += 1
        best = max(best, cur)
        cur = 0
        i += 1
    return (n, runs, best)
name = sys.argv[1]
c = CDAR(name)
rows = []
for i in range(c.count):
    o, ds, s = c.entries[i]
    sample = c.peek(i, 300000)
    magic = sample[:4]
    n, runs, best = kanji_score(sample)
    rows.append(dict(idx=i, raw=s, dec=ds, magic=magic, kanji=n, runs=runs, best=best))
with open(name.split('/')[-1] + '.scan.pkl', 'wb') as f:
    pickle.dump(rows, f)
print('scanned', c.count, 'entries ->', name.split('/')[-1] + '.scan.pkl')
from collections import Counter
mags = Counter((r['magic'] for r in rows))
print('magic counter:', mags.most_common(12))
rows.sort(key=lambda r: -r['kanji'])
print('top 25 by kanji:')
for r in rows[:25]:
    print(f"  entry {r['idx']:5d}: raw={r['raw']:9d} dec={r['dec']:9d} kanji={r['kanji']:7d} runs={r['runs']:6d} best={r['best']:4d} magic={r['magic'].hex()}")
