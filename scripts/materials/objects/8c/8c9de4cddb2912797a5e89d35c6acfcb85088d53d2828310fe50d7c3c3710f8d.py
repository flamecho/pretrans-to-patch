"""判别文字码 vs 控制码: 用每样本平均 LM 得分 (per-sample score)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math
P = json.load(open('pairs.json'))
LM = json.load(open('lm2.json'))
uni = dict(LM['uni'])
bi = dict(LM['bi'])
tri = dict(LM['tri'])
TU = sum(uni.values())
SEED = {197: 'ま', 15: 'せ', 65: 'ん', 148: '、', 16: 'あ', 6: 'り', 170: 'が'}

def lb(a, b):
    if not a or not b:
        return 0.0
    return math.log((bi.get(a + b, 0) + 0.05) / (uni.get(a, 0) + 10))

def lt(a, b, c):
    if not a or not b or (not c):
        return 0.0
    return math.log((tri.get(a + b + c, 0) + 0.02) / (bi.get(a + b, 0) + 3))
CAND = _ptp_config.value('text_data_cc4b3abd21')
OBS = collections.defaultdict(list)
for pre, g, post in P:
    gb = bytes.fromhex(g)
    L = len(gb)
    if L != 1 or not post:
        continue
    OBS[gb[0]].append((pre[-1:] if pre else '', post[:1]))
res = []
for b, samples in OBS.items():
    if len(samples) < 20:
        continue
    ss = samples if len(samples) <= 200 else samples[::len(samples) // 200]
    bests = -1e+18
    bc = None
    for c in CAND:
        s = 0.0
        for a, z in ss:
            s += lt(a, c, z) * 1.5 + lb(a, c) + lb(c, z)
        if s > bests:
            bests = s
            bc = c
    res.append((bests / len(ss), b, bc, len(samples)))
res.sort(reverse=True)
print('=== per-sample score 排名 (高=像文字码) ===')
for sc, b, c, n in res[:45]:
    mark = '*' if b in SEED else ' '
    print('  %s%02x -> %s  score=%.2f n=%d' % (mark, b, c, sc, n))
print('  ...')
for sc, b, c, n in res[-25:]:
    print('   %02x -> %s  score=%.2f n=%d' % (b, c, sc, n))
