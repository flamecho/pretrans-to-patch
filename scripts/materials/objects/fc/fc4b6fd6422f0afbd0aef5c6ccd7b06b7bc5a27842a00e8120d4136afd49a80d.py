"""EM v3: 全部 gap 字节都参与, 强正则 (惩罚高频字滥用), tri 增强"""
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
MAXU = max(uni.values())

def lu(c):
    return math.log((uni.get(c, 0) + 1) / TU)

def lq(c):
    return -math.log(1 + uni.get(c, 0) / TU * 20)

def lb(a, b):
    if not a or not b:
        return -5.0
    return math.log((bi.get(a + b, 0) + 0.05) / (uni.get(a, 0) + 10))

def lt(a, b, c):
    if not a or not b or (not c):
        return 0.0
    return math.log((tri.get(a + b + c, 0) + 0.02) / (bi.get(a + b, 0) + 3))
CAND = _ptp_config.value('text_data_52e64e0cdb')
OBS = collections.defaultdict(list)
for pre, g, post in P:
    gb = bytes.fromhex(g)
    L = len(gb)
    if L == 0 or L > 8:
        continue
    for k, b in enumerate(gb):
        a = pre[-1:] if k == 0 and pre else ''
        z = post[:1] if k == L - 1 and post else ''
        OBS[b].append((a, z))
print('codes with obs:', len(OBS), 'total obs', sum((len(v) for v in OBS.values())))
code = {b: max(CAND, key=lambda c: lu(c)) for b in OBS}
for it in range(10):
    for b, samples in OBS.items():
        if b in SEED:
            code[b] = SEED[b]
            continue
        ss = samples if len(samples) <= 400 else samples[::len(samples) // 400]
        best = None
        bs = -1e+18
        for c in CAND:
            s = 0.0
            for a, z in ss:
                if a and z:
                    s += 1.3 * lt(a, c, z) + 0.7 * lb(a, c) + 0.7 * lb(c, z)
                elif a:
                    s += lb(a, c)
                elif z:
                    s += lb(c, z)
                else:
                    s += 0
            s += 0.05 * lu(c) + 0.8 * lq(c)
            if s > bs:
                bs = s
                best = c
        code[b] = best
print('=== result (top 80 by n) ===')
for b, n in sorted(((b, len(s)) for b, s in OBS.items()), key=lambda x: -x[1])[:80]:
    mark = '*' if b in SEED else ' '
    print('  %s%02x -> %s (n=%d)' % (mark, b, code[b], n))
print()
print('种子串 c50f41941006aa ->', ''.join((code.get(b, '?') for b in [197, 15, 65, 148, 16, 6, 170])))
print('5c090aad ->', ''.join((code.get(b, '?') for b in [92, 9, 10, 173])))
print('94080ec4 ->', ''.join((code.get(b, '?') for b in [148, 8, 14, 196])))
json.dump({str(k): v for k, v in code.items()}, open('code3.json', 'w'), ensure_ascii=False)
