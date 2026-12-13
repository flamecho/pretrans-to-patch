"""优化版: 用 LM 给 22 开头的 gap 填 kana。
限制: CAND 只取高频 40 个假名; maxlen 2; 只在 top 样本上跑。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, collections, json, math, itertools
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
L = json.load(open('lm2.json'))
uni = dict(L['uni'])
bi = dict(L['bi'])
tri = dict(L['tri'])
CAND = [c for c, _ in sorted(uni.items(), key=lambda x: -x[1])[:60] if 12353 <= ord(c) <= 12439 or c in '、。「」？！ー…をは']
CAND = list(dict.fromkeys(CAND))
print('候选数:', len(CAND), CAND[:30])
samples = []
for kk, C, sz in ents:
    d = blob[C:C + sz]
    R = runs(d)
    for a in range(len(R) - 1):
        g = d[R[a][1]:R[a + 1][0]]
        lb = R[a][2][-8:]
        rb = R[a + 1][2][:8]
        if 1 <= len(g) <= 6 and len(lb) >= 2 and (len(rb) >= 2):
            samples.append((g, lb, rb))
s22 = [(g, lb, rb) for g, lb, rb in samples if g[0] == 34]
print('总样本', len(samples), '22开头', len(s22))

def best_fill(lb, rb, maxlen=2):
    best = (None, -1e+18)
    for L2 in range(1, maxlen + 1):
        for combo in itertools.product(CAND, repeat=L2):
            s = ''.join(combo)
            v = math.log(bi.get(lb[-1] + s[0], 0) + 1e-09) + math.log(bi.get(s[-1] + rb[0], 0) + 1e-09)
            for i in range(len(s) - 1):
                v += math.log(bi.get(s[i] + s[i + 1], 0) + 1e-09) * 1.3
            if len(lb) >= 2:
                v += math.log(tri.get(lb[-2:] + s[0], 0) + 1e-09) * 1.5
            if len(rb) >= 2:
                v += math.log(tri.get(s[-1] + rb[:2], 0) + 1e-09) * 1.5
            if v > best[1]:
                best = (s, v)
    return best
res = []
for g, lb, rb in s22[:4000]:
    f, v = best_fill(lb, rb)
    res.append({'g': g.hex(), 'len': len(g), 'lb': lb, 'rb': rb, 'fill': f, 'score': round(v, 1)})
json.dump(res, open('gap22.json', 'w'), ensure_ascii=False)
print('已存, 前 60:')
for r in res[:60]:
    print('  %-12s len=%d  %s[%s]%s' % (r['g'], r['len'], r['lb'][-4:], r['fill'], r['rb'][:4]))
