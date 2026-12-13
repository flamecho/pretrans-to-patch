"""迭代 EM: 用上下文填空 + 自身解码重建 LM, 解出 1 字节码表。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, math, collections, struct, sys
L = json.load(open('lm2.json'))
uni = dict(L['uni'])
bi = dict(L['bi'])
tri = dict(L['tri'])
V = sum(uni.values())
TB = sum(bi.values())
CTX = {int(k): v for k, v in json.load(open('ctx.json')).items()}
KNOWN = {200: 'な', 197: 'ま', 170: 'が', 15: 'せ', 148: '、', 16: 'あ', 6: 'り', 65: 'ん', 92: 'し', 9: 'く'}
CAND = [chr(c) for c in range(12353, 12439)] + list('、。「」？！ー…はをにがでしゃっ') + list('はがをにでとし') + ['\u3000']
CAND = list(dict.fromkeys(CAND))

def logp(a, b, c):
    """log P(c | a,b) with backoff"""
    if c is None:
        return 0.0
    if a and b:
        num = tri.get(a + b + c, 0)
        den = tri.get(a + b, 0)
        if den >= 3:
            return math.log((num + 0.1) / (den + 0.1 * len(CAND)))
    if b:
        return math.log((bi.get(b + c, 0) + 0.2) / (uni.get(b, 0) + 0.2 * len(CAND)))
    return math.log((uni.get(c, 0) + 0.5) / (V + 0.5 * len(CAND)))

def solve(table, iters=4):
    for it in range(iters):
        nxt = {}
        for code, samps in CTX.items():
            if code in KNOWN:
                nxt[code] = KNOWN[code]
                continue
            good = [(l, r) for l, r in samps if len(l) >= 1 and len(r) >= 1]
            if len(good) < 8:
                continue
            sc = {}
            for ch in CAND:
                s = 0.0
                for l, r in good:
                    s += logp(l[-2] if len(l) >= 2 else l[-1], l[-1], ch)
                    s += logp(l[-1], ch, r[0])
                    s += logp(ch, r[0], r[1] if len(r) >= 2 else None)
                sc[ch] = s / len(good)
            best = max(sc.items(), key=lambda x: x[1])
            nxt[code] = best[0]
        table = nxt
    return table
t = solve(KNOWN)
print('solved', len(t), 'codes')
rows = sorted(t.items(), key=lambda x: -len(CTX.get(x[0], [])))
for code, ch in rows[:60]:
    print('  %#04x (%5d) -> %s' % (code, len(CTX.get(code, [])), ch))
json.dump({str(k): v for k, v in t.items()}, open('em_table.json', 'w'), ensure_ascii=False)
