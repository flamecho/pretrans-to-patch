"""EM 求解 1 字节码表: 只用单字节 gap 样本, 用游戏自身 unigram+bigram 打分"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, math
P = json.load(open('pairs.json'))
LM = json.load(open('lm.json'))
uni = dict(LM['uni'])
bi = dict(LM['bi'])
total_uni = sum(uni.values())
import math

def loguni(c):
    return math.log((uni.get(c, 0) + 0.01) / total_uni)

def logbi(a, b):
    if not a or not b:
        return -8.0
    return math.log((bi.get(a + b, 0) + 0.005) / (uni.get(a, 0) + 1))
CAND = _ptp_config.value('text_data_620d0341cf')
obs = collections.defaultdict(list)
for pre, g, post in P:
    gb = bytes.fromhex(g)
    if len(gb) == 1 and post:
        obs[gb[0]].append((pre[-1:] if pre else '', post[:1]))
print('single-byte gap codes:', len(obs))
code = {}
for b in obs:
    code[b] = max(CAND, key=lambda c: loguni(c))
for it in range(6):
    for b, samples in obs.items():
        best = None
        bs = -1e+18
        for c in CAND:
            s = 0.0
            for a, z in samples:
                s += logbi(a, c) + logbi(c, z) + 0.3 * loguni(c)
            if s > bs:
                bs = s
                best = c
        code[b] = best
print('--- solved single-byte code table (top by freq) ---')
cnt = collections.Counter()
for b, s in obs.items():
    cnt[b] = len(s)
for b, n in cnt.most_common(60):
    print('  %02x -> %s   (n=%d)' % (b, code[b], n))
print()
print('=== 验证: c50f41941006aa 的每个字节 ===')
for b in [197, 15, 65, 148, 16, 6, 170]:
    print('  %02x -> %s' % (b, code.get(b, '?')))
json.dump({str(k): v for k, v in code.items()}, open('code1.json', 'w'), ensure_ascii=False)
