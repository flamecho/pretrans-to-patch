"""优化版 gap 迭代: 用 bigram 直接查表选字, 不用笛卡尔积。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, math
blob = open('out1/event.enc', 'rb').read()
n = struct.unpack('<I', blob[:4])[0]
ents = []
for k in range(n):
    A, B, C = struct.unpack('<3I', blob[16 + 12 * k:28 + 12 * k])
    sz = A & 2147483647
    if C and 40 <= sz <= len(blob):
        ents.append((k, C, sz))

def islead(c):
    return 129 <= c <= 159 or 224 <= c <= 252

def istrail(c):
    return 64 <= c <= 126 or 128 <= c <= 252

def isjp(ch):
    o = ord(ch)
    return 12353 <= o <= 12543 or 19968 <= o <= 40959 or 12289 <= o <= 12351 or (65281 <= o <= 65376) or (o == 8230) or (o == 12288)

def runs(d):
    res = []
    i = 0
    while i < len(d) - 1:
        if islead(d[i]) and istrail(d[i + 1]):
            j = i
            ch = []
            while j < len(d) - 1 and islead(d[j]) and istrail(d[j + 1]):
                try:
                    ch.append(d[j:j + 2].decode('cp932'))
                except:
                    break
                j += 2
            t = ''.join(ch)
            if len(t) >= 2 and sum((1 for x in t if isjp(x))) / len(t) >= 0.6:
                res.append((i, j, t))
            i = max(j, i + 1)
        else:
            i += 1
    return res
LEX = []
for kk, C, sz in ents:
    d = blob[C:C + sz]
    R = runs(d)
    seq = []
    for a in range(len(R)):
        g = d[R[a][1]:R[a + 1][0]] if a + 1 < len(R) else b''
        seq.append((R[a][2], g))
    LEX.append(seq)
L = json.load(open('lm2.json'))
uniL = dict(L['uni'])
biL = dict(L['bi'])
triL = dict(L['tri'])
CAND = [c for c, _ in sorted(uniL.items(), key=lambda x: -x[1]) if 12353 <= ord(c) <= 12439 or c in '、。「」？！ー…をはがにでとし'][:60]
CAND = list(dict.fromkeys(CAND))

def build_lm(texts):
    uni = collections.Counter()
    bi = collections.Counter()
    tri = collections.Counter()
    for t in texts:
        for i, ch in enumerate(t):
            uni[ch] += 1
            if i >= 1:
                bi[t[i - 1] + ch] += 1
            if i >= 2:
                tri[t[i - 2:i] + ch] += 1
    return (uni, bi, tri)

def best_fill(lb, rb, uni, bi, tri):
    if not lb or not rb:
        return None
    bl = lb[-1]
    br = rb[0]
    best = (None, -1e+18)
    for L2 in (1, 2):
        for combo in [(c,) for c in CAND] if L2 == 1 else [(a, b) for a in CAND for b in CAND]:
            s = ''.join(combo)
            v = math.log(bi.get(bl + s[0], 0) + 1e-09) + math.log(bi.get(s[-1] + br, 0) + 1e-09)
            for i in range(len(s) - 1):
                v += math.log(bi.get(s[i] + s[i + 1], 0) + 1e-09) * 1.3
            if len(lb) >= 2:
                v += math.log(tri.get(lb[-2:] + s[0], 0) + 1e-09) * 1.5
            if len(rb) >= 2:
                v += math.log(tri.get(s[-1] + rb[:2], 0) + 1e-09) * 1.5
            if v > best[1]:
                best = (s, v)
    return best
tbl = {}
for it in range(6):
    texts = []
    for seq in LEX:
        t = ''
        for tx, g in seq:
            t += tx
            if g:
                f = tbl.get(g.hex())
                if f:
                    t += f
        texts.append(t)
    uni, bi, tri = build_lm(texts)
    cand = collections.defaultdict(collections.Counter)
    for seq in LEX:
        for k in range(len(seq) - 1):
            tx, g = seq[k]
            if not g or g.hex() in tbl:
                continue
            if len(g) > 6:
                continue
            lb = tx[-6:]
            rb = seq[k + 1][0][:6]
            r = best_fill(lb, rb, uni, bi, tri)
            if r and r[0]:
                cand[g.hex()][''.join(r[0])] += 1
    added = 0
    for gx, c in cand.items():
        if len(c) == 1:
            tbl[gx] = list(c)[0]
            added += 1
    print('iter %d: 字典 %d (+%d)  LM bi=%d tri=%d' % (it, len(tbl), added, len(bi), len(tri)))
json.dump(tbl, open('gapdict.json', 'w'), ensure_ascii=False)
print('已存 gapdict.json, 条数', len(tbl))
