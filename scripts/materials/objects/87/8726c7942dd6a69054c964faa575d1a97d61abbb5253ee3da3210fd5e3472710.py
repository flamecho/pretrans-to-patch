"""扫描 CDAR 中所有条目的日语文本密度（cp932 检测）。"""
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

    def data(self, i, maxfull=8000000):
        o, ds, s = self.entries[i]
        blob = self.raw(i)
        if len(blob) >= 2 and blob[0] == 120:
            try:
                if ds <= maxfull:
                    return zlib.decompress(blob)
                dob = zlib.decompressobj()
                return dob.decompress(blob, 2000000)
            except Exception:
                try:
                    return zlib.decompressobj().decompress(blob, 2000000)
                except Exception:
                    pass
        return blob[:min(len(blob), 2000000)] if ds > maxfull else blob

def valid_pair(b1, b2):
    return (129 <= b1 <= 159 or 224 <= b1 <= 252) and (64 <= b2 <= 126 or 128 <= b2 <= 252) and (b2 != 127)
JP_CH = re.compile('[\u3000-ヿ一-鿿！-｠ぁ-ゟ]')

def text_runs(d):
    """找连续 cp932 日文串：返回 (总日文字符数, 串数, 最长串字符数)"""
    total = 0
    runs = 0
    best = 0
    i = 0
    L = len(d)
    cur = 0
    while i < L - 1:
        b = d[i]
        if valid_pair(b, d[i + 1]):
            pair = d[i:i + 2]
            try:
                ch = pair.decode('cp932')
            except Exception:
                cur = 0
                i += 1
                continue
            if len(ch) == 1 and JP_CH.match(ch):
                total += 1
                cur += 1
                i += 2
                continue
            elif len(ch) == 1 and '０' <= ch <= '～':
                cur += 1
                i += 2
                continue
        if b in (10, 13) and cur >= 4:
            i += 1
            continue
        if b == 0 and cur >= 6:
            runs += 1
            best = max(best, cur)
        cur = 0
        i += 1
    if cur >= 6:
        runs += 1
        best = max(best, cur)
    return (total, runs, best)
name = sys.argv[1]
c = CDAR(name)
rows = []
for i in range(c.count):
    d = c.data(i)
    t, r, b = text_runs(d)
    rows.append(dict(idx=i, dec=len(d), jp=t, runs=r, best=b, head=d[:16]))
out = name.split('/')[-1] + '.text.pkl'
with open(out, 'wb') as f:
    pickle.dump(rows, f)
rows.sort(key=lambda r: -r['jp'])
print(f'== {name} == scanned {c.count}')
print('top 40 by jp chars:')
for r in rows[:40]:
    print(f"  e{r['idx']:5d}: dec={r['dec']:9d} jp={r['jp']:7d} runs={r['runs']:5d} best={r['best']:4d} head={r['head'].hex()}")
