raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, zlib, collections, sys, json
P = 'iso/PSP_GAME/USRDIR/KOEID0.BIN'
f = open(P, 'rb')
hdr = f.read(32)
tbl = f.read(154768 - 32)
f.seek(154768)
pool = f.read(300000)
n = len(tbl) // 16
recs = []
for i in range(n):
    no, a, b, c = struct.unpack_from('<IIII', tbl, 16 * i)
    s = pool[no - 154768:]
    e = s.find(b'\x00')
    recs.append((s[:e].decode('cp932', 'replace'), a, b, c, no))
del pool, tbl

def get(i):
    _, a, b, c, no = recs[i]
    f.seek(b)
    blob = f.read(c if c else 1)
    if blob[:1] == b'x':
        try:
            return zlib.decompress(blob)
        except Exception:
            return blob
    return blob
JP = lambda s: sum((1 for ch in s if 'ぁ' <= ch <= 'ゟ' or 'ァ' <= ch <= 'ヿ' or '一' <= ch <= '鿿'))

def jpruns(d, minlen=4):
    """count maximal runs decoding to >=minlen japanese chars"""
    total = 0
    best = 0
    i = 0
    L = len(d)
    while i < L - 1:
        b = d[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            j = i
            while j < L - 1:
                c = d[j]
                if 129 <= c <= 159 or 224 <= c <= 239:
                    j += 2
                elif 64 <= c <= 126 or 128 <= c <= 252:
                    j += 1
                else:
                    break
            try:
                s = d[i:j].decode('cp932')
                k = JP(s)
                if k >= 3:
                    total += k
                    best = max(best, k)
            except Exception:
                pass
            i = j if j > i else i + 2
        else:
            i += 1
    return (total, best)
out = []
mags = collections.Counter()
for i in range(n):
    try:
        d = get(i)
    except Exception as e:
        out.append((i, recs[i][0], 0, 0, 0, 'ERR'))
        continue
    m = d[:4]
    jt, jb = jpruns(d)
    out.append((i, recs[i][0], len(d), jt, jb, m.hex()))
    mags[m[:3]] += 1
    if i % 1000 == 0:
        print('...', i, file=sys.stderr)
json.dump(out, open('scan.json', 'w'))
print('magics:', mags.most_common(30))
tot = sum((o[3] for o in out))
print('total jp chars in archive:', tot)
out.sort(key=lambda x: -x[3])
print('top 40 by japanese text:')
for o in out[:40]:
    print(o)
