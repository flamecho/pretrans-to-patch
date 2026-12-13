raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, numpy as np
from collections import Counter, defaultdict
lm = pickle.load(open(_ptp_config.value('input_669997d55a'), 'rb'))
bi, uni = (lm['bi'], lm['uni'])
cands = list(_ptp_config.value('text_data_2944ab0831'))
cands += list(_ptp_config.value('text_data_754f3e74b1'))
cands += list('、。！？…「」『』（）：；・ー～／＼＋－＝≠＜＞＃＆＊＠％２３４５６７８９０')
cands = list(dict.fromkeys(cands))
cidx = {c: i for i, c in enumerate(cands)}
N = len(cands)
msgs = pickle.load(open(_ptp_config.value('input_4e952d4f3d'), 'rb'))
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
        if j >= 0 and t[j][1] in cidx:
            befidx[v].append(cidx[t[j][1]])
        j = i + 1
        while j < L and t[j][0] == 'c':
            j += 1
        if j < L and t[j][1] in cidx:
            aftidx[v].append(cidx[t[j][1]])
print('codes', len(cnt))
DEF = -9.0
uniarr = np.zeros(N)
for c, n in uni.items():
    if c in cidx:
        uniarr[cidx[c]] = n
res = {}
for code in cnt:
    B = np.array(befidx[code], dtype=np.int64)
    A = np.array(aftidx[code], dtype=np.int64)
    score = np.zeros(N)
    ub, ubc = np.unique(B, return_counts=True)
    ua, uac = np.unique(A, return_counts=True)
    for b, w in zip(ub, ubc):
        bc = cands[b]
        ub_ = uni.get(bc, 0)
        for j, cand in enumerate(cands):
            k = bi.get((bc, cand), 0)
            score[j] += w * (np.log(k / ub_) if k > 0 and ub_ > 0 else DEF)
    for a, w in zip(ua, uac):
        ac = cands[a]
        for j, cand in enumerate(cands):
            k = bi.get((cand, ac), 0)
            uc = uni.get(cand, 0)
            score[j] += w * (np.log(k / uc) if k > 0 and uc > 0 else DEF)
    res[code] = sorted(((score[j], cands[j]) for j in np.argsort(-score)[:6]), reverse=True)
pickle.dump(res, open(_ptp_config.value('input_64a7eb1b82'), 'wb'), -1)
for code in sorted(res, key=lambda c: -cnt[c])[:60]:
    print('0x%02x n=%d -> %s' % (code, cnt[code], ' '.join(('%s(%.0f)' % (c, s) for s, c in res[code][:3]))))
