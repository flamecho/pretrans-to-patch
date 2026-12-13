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

def lu(c):
    return math.log((uni.get(c, 0) + 1) / TU)

def lb(a, b):
    if not a or not b:
        return -6.0
    return math.log((bi.get(a + b, 0) + 0.1) / (uni.get(a, 0) + 20))

def lt(a, b, c):
    if not a or not b or (not c):
        return 0.0
    return math.log((tri.get(a + b + c, 0) + 0.05) / (bi.get(a + b, 0) + 5))
CAND = _ptp_config.value('text_data_1dce371a0c')
SINGLE = collections.defaultdict(list)
for pre, g, post in P:
    gb = bytes.fromhex(g)
    if len(gb) == 1 and post:
        SINGLE[gb[0]].append((pre[-2:] if pre else '', post[:2]))
code = {}
for b in SINGLE:
    code[b] = max(CAND, key=lu)
for it in range(8):
    for b, samples in SINGLE.items():
        if b in SEED:
            code[b] = SEED[b]
            continue
        best = None
        bs = -1e+18
        for c in CAND:
            s = 0.0
            for pre2, post2 in samples:
                a = pre2[-1:] if pre2 else ''
                s += 1.0 * lu(c) + 1.0 * lb(a, c) + 1.2 * lb(c, post2[:1]) + 0.6 * lt(a, c, post2[:1])
            if s > bs:
                bs = s
                best = c
        code[b] = best
print('=== EM result (top 70 by n) ===')
cnt = {b: len(s) for b, s in SINGLE.items()}
for b, n in sorted(cnt.items(), key=lambda x: -x[1])[:70]:
    mark = '*' if b in SEED else ' '
    print('  %s%02x -> %s  (n=%d)' % (mark, b, code[b], n))
print()
print('=== 验证种子串 c50f41941006aa (应为 ません、ありが) ===')
print('  ', ''.join((code.get(b, '?') for b in [197, 15, 65, 148, 16, 6, 170])))
print('=== 验证 5c090aad (应为 しく) ===')
print('  ', ''.join((code.get(b, '?') for b in [92, 9, 10, 173])))
json.dump({str(k): v for k, v in code.items()}, open('code2.json', 'w'), ensure_ascii=False)
