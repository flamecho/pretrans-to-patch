"""对每个码, 统计"在所有上下文中一致的完成字", 用 bigram 计数加权投票。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, math, collections
L = json.load(open('lm2.json'))
uni = dict(L['uni'])
bi = dict(L['bi'])
tri = dict(L['tri'])
CTX = {int(k): v for k, v in json.load(open('ctx.json')).items()}
V = sum(uni.values())
CAND = [chr(c) for c in range(12353, 12439)] + list('、。「」？！ー…') + ['を', 'は', 'が', 'に', 'で', 'と', 'し', 'て', 'っ', 'ゃ', 'ゅ', 'ょ', 'ん', 'だ', 'の', 'も', 'た', 'か', 'ら', 'り', 'く', 'せ', 'ま', 'な', 'あ', 'い', 'う', 'え', 'お', 'す']
CAND = list(dict.fromkeys(CAND))

def vote(code, samps):
    sc = collections.Counter()
    n = 0
    for l, r in samps:
        if not l or not r:
            continue
        n += 1
        for ch in CAND:
            v = 0.0
            v += math.log(bi.get(l[-1] + ch, 0) + 1e-09)
            v += math.log(bi.get(ch + r[0], 0) + 1e-09)
            if len(l) >= 2:
                v += math.log(tri.get(l[-2] + l[-1] + ch, 0) + 1e-09) * 1.5
            if len(r) >= 2:
                v += math.log(tri.get(ch + r[0] + r[1], 0) + 1e-09) * 1.5
            v += math.log(uni.get(ch, 0) + 1e-09) * 0.3
            sc[ch] += v
    if n == 0:
        return None
    return ([(c, round(s / n, 3)) for c, s in sc.most_common(3)], n)
res = {}
for code, samps in CTX.items():
    v = vote(code, samps)
    if v:
        res[code] = v
seeds = {200: 'な', 197: 'ま', 170: 'が', 15: 'せ', 148: '、', 16: 'あ', 6: 'り', 65: 'ん', 92: 'し', 9: 'く'}
rows = sorted(res.items(), key=lambda x: -x[1][1])
print('%-5s %-26s %-6s %s' % ('code', 'top3', 'n', 'seed'))
for code, (top, n) in rows[:70]:
    print('%-5x %-26s %-6d %s' % (code, ' '.join(('%s%.1f' % (a, b) for a, b in top)), n, seeds.get(code, '')))
json.dump({str(k): v[0][0][0] for k, v in res.items()}, open('fill2.json', 'w'), ensure_ascii=False)
