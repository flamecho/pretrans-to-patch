raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, numpy as np
from collections import Counter, defaultdict
lm = pickle.load(open(_ptp_config.value('input_5c479fbe28'), 'rb'))
bi, uni = (lm['bi'], lm['uni'])
tot = sum(uni.values())
cands = list('、。！？…「」『』（）：；・ー～／＼＋－＝≠＜＞＃＆＊＠％２３４５６７８９０')
cands += list(_ptp_config.value('text_data_62049b188b'))
cands += list(_ptp_config.value('text_data_48006352b4'))
cands = list(dict.fromkeys(cands))
N = len(cands)

def prob_after(b, ch):
    return (bi.get((b, ch), 0) + 0.05) / (uni.get(b, 0) + 0.05 * N)

def prob_before(ch, a):
    return (bi.get((ch, a), 0) + 0.05) / (uni.get(ch, 0) + 0.05 * N)
msgs = pickle.load(open(_ptp_config.value('input_68f99eed2b'), 'rb'))
toks_all = []
for mid, b in msgs:
    t = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            try:
                t.append(('k', b[m:m + 2].decode('cp932')))
            except:
                t.append(('k', '?'))
            m += 2
            continue
        t.append(('c', x))
        m += 1
    if t:
        toks_all.append(t)
cnt = Counter()
befidx = defaultdict(list)
aftidx = defaultdict(list)
for t in toks_all:
    L = len(t)
    for i in range(L):
        typ, v = t[i]
        if typ != 'c':
            continue
        cnt[v] += 1
        j = i - 1
        while j >= 0 and t[j][0] == 'c':
            j -= 1
        if j >= 0:
            befidx[v].append(t[j][1])
        j = i + 1
        while j < L and t[j][0] == 'c':
            j += 1
        if j < L:
            aftidx[v].append(t[j][1])
print('codes', len(cnt))
res = {}
for code in cnt:
    B = Counter(befidx[code])
    A = Counter(aftidx[code])
    scs = []
    for ch in cands:
        s = 0.0
        for b, w in B.items():
            s += w * math.log(prob_after(b, ch))
        for a, w in A.items():
            s += w * math.log(prob_before(ch, a))
        s /= sum(B.values()) + sum(A.values()) + 1e-09
        scs.append((s, ch))
    scs.sort(reverse=True)
    res[code] = scs[:5]
pickle.dump(res, open(_ptp_config.value('input_3ec4d128e9'), 'wb'), -1)
for code in sorted(res, key=lambda c: -cnt[c])[:50]:
    print('0x%02x n=%d -> %s' % (code, cnt[code], ' '.join(('%s(%.2f)' % (c, s) for s, c in res[code][:3]))))
