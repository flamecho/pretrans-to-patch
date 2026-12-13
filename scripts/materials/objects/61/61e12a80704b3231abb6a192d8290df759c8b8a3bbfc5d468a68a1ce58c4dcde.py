"""对 50 个高置信样本做穷举位流搜索:
 payload bits (MSB/LSB first) -> 按 w 位切 -> 每个符号映射到一个 kana。
 评分: 同一符号值对应同一 kana 的比例。允许最末尾若干 bit 未使用。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, collections, itertools
data = json.load(open('gap22.json'))
bygap = collections.defaultdict(collections.Counter)
for d in data:
    bygap[d['g']][d['fill']] += 1
rel = []
for g, c in bygap.items():
    if sum(c.values()) >= 3 and len(c) == 1:
        rel.append((bytes.fromhex(g)[1:], list(c)[0]))
print('样本:', len(rel))

def bitseq(bs, msb):
    out = []
    for b in bs:
        if msb:
            for i in range(7, -1, -1):
                out.append(b >> i & 1)
        else:
            for i in range(8):
                out.append(b >> i & 1)
    return out
best = []
for msb in (True, False):
    for w in range(6, 21):
        pair = collections.defaultdict(collections.Counter)
        used = 0
        for pl, fill in rel:
            bt = bitseq(pl, msb)
            syms = []
            for i in range(0, len(bt) - w + 1, w):
                v = 0
                for j in range(w):
                    v = v << 1 | bt[i + j]
                syms.append(v)
            if len(syms) != len(fill):
                continue
            used += 1
            for v, ch in zip(syms, fill):
                pair[v][ch] += 1
        if used < 10:
            continue
        cons = []
        for v, c in pair.items():
            t = sum(c.values())
            if t >= 2:
                cons.append(max(c.values()) / t)
        score = sum(cons) / len(cons) if cons else 0
        best.append((score, used, w, msb, len(pair)))
best.sort(reverse=True)
print()
print('score used w   order distinct')
for s, u, w, m, nd in best[:20]:
    print('  %.3f %-5d %-3d %-5s %d' % (s, u, w, 'MSB' if m else 'LSB', nd))
