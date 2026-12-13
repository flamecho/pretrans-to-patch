raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, math
ctx = {int(k): v for k, v in json.load(open('ctx.json')).items()}
L = json.load(open('lm2.json'))
uni = dict(L['uni'])
bi = dict(L['bi'])
tri = dict(L['tri'])
V = sum(uni.values())
TB = sum(bi.values())
TT = sum(tri.values())

def p3(a, b, c):
    if a is None:
        return math.log((uni.get(b, 0) + 0.2) / (V + 0.2 * 7000))
    if c is None:
        return math.log((uni.get(b, 0) + 0.2) / (V + 0.2 * 7000))
    return math.log((tri.get(a + b + c, 0) + 0.05) / (TB + 0.05 * 7000)) - math.log((bi.get(a + b, 0) + 0.05) / (TB + 0.05 * 7000))
CAND = _ptp_config.value('text_data_35130970b5')
res = {}
for c, samps in ctx.items():
    good = [(L_, R_) for L_, R_ in samps if len(L_) >= 2 and len(R_) >= 1]
    if len(good) < 4:
        continue
    sc = {}
    for ch in CAND:
        s = 0.0
        for l_, r_ in good:
            s += p3(l_[-2], l_[-1], ch) + p3(l_[-1], ch, r_[0]) + p3(ch, r_[0], r_[1] if len(r_) > 1 else None)
        sc[ch] = s / len(good)
    top = sorted(sc.items(), key=lambda x: -x[1])[:3]
    res[c] = (top, len(good))
seeds = {200: 'な', 197: 'ま', 170: 'が', 15: 'せ', 148: '、', 16: 'あ', 6: 'り', 65: 'ん'}
print('%-5s %-22s %-6s %s' % ('code', 'top3', 'n', 'seed'))
for c in sorted(res, key=lambda x: -res[x][1])[:45]:
    top, n = res[c]
    print('%-5x %-22s %-6d %s' % (c, ' '.join(('%s%.1f' % (a, b) for a, b in top)), n, seeds.get(c, '')))
json.dump({str(k): v[0] for k, v in res.items()}, open('solve1.json', 'w'), ensure_ascii=False)
