raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math
from collections import Counter, defaultdict
lm = pickle.load(open(_ptp_config.value('input_e4b6c9d467'), 'rb'))
bi, uni = (lm['bi'], lm['uni'])
cands = list(_ptp_config.value('text_data_ed047c4ae2'))
cands += list(_ptp_config.value('text_data_4ee6b3b6ff'))
cands += list('、。！？…「」『』（）：；・ー～／＼＋－＝≠＜＞＃＆＊＠％２３４５６７８９０')
cands = list(dict.fromkeys(cands))
msgs = pickle.load(open(_ptp_config.value('input_18e9f9658b'), 'rb'))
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
bef = defaultdict(list)
aft = defaultdict(list)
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
            bef[v].append(t[j][1])
        j = i + 1
        while j < L and t[j][0] == 'c':
            j += 1
        if j < L:
            aft[v].append(t[j][1])
print('codes', len(cnt), 'toks', len(toks_all))

def sc(ch, B, A):
    s = 0.0
    n = 0
    for cb in B:
        c = (cb, ch)
        s += math.log(bi[c] / uni[cb]) if bi.get(c, 0) > 0 else -9
        n += 1
    for ca in A:
        c = (ch, ca)
        s += math.log(bi[c] / uni[ch]) if bi.get(c, 0) > 0 else -9
        n += 1
    return s / max(n, 1)
res = {}
for code in cnt:
    B = bef[code]
    A = aft[code]
    res[code] = sorted(((sc(c, B, A), c) for c in cands), reverse=True)[:6]
pickle.dump(res, open(_ptp_config.value('input_1d119168dc'), 'wb'), -1)
for code in sorted(res, key=lambda c: -cnt[c])[:50]:
    print('0x%02x n=%d -> %s' % (code, cnt[code], ' '.join(('%s(%.1f)' % (c, s) for s, c in res[code][:3]))))
