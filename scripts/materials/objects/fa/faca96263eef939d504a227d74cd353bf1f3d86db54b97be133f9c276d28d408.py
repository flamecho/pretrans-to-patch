"""EM: decode with current map -> build domain LM from decoded text -> re-solve."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, math, random, collections
import numpy as np
random.seed(101)
np.random.seed(101)
D0 = pickle.load(open(_ptp_config.value('input_658a60389e'), 'rb'))
FLOOR0 = D0['FLOOR']
bi0 = dict(D0['logbi_keys'])
uni0 = D0['uni']
blocks = pickle.load(open(_ptp_config.value('input_329064b801'), 'rb'))
mp0 = pickle.load(open(_ptp_config.value('input_69542d5a22'), 'rb'))['mapping']

def decode(b, mp):
    o = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    o.append(b[m:m + 2].decode('cp932'))
                except Exception:
                    o.append(None)
                m += 2
                continue
        o.append(mp.get(x))
        m += 1
    return [c for c in o if c]
dom_uni = collections.Counter()
dom_bi = collections.Counter()
texts = []
for b in blocks:
    ts = decode(b, mp0)
    texts.append(ts)
    for i, c in enumerate(ts):
        dom_uni[c] += 1
        if i:
            dom_bi[ts[i - 1], c] += 1
print('domain tokens', sum(dom_uni.values()), 'types', len(dom_uni), 'bigrams', len(dom_bi))
V0 = sorted({a for a, b in bi0} | {b for a, b in bi0} | set(uni0) | set(dom_uni))
W = 0.5
tot0 = sum(uni0.values())
totd = sum(dom_uni.values())
uni = {c: (1 - W) * uni0.get(c, 1) / tot0 + W * dom_uni.get(c, 1) / totd for c in V0}
bi = {}
for (a, b), p in bi0.items():
    bi[a, b] = math.exp(p)
for (a, b), c in dom_bi.items():
    pd = c / max(1, dom_uni[a])
    bi[a, b] = (1 - W) * bi.get((a, b), math.exp(FLOOR0)) + W * pd
FLOOR = math.log(1e-09)
bi = {k: math.log(max(v, 1e-09)) for k, v in bi.items()}
pickle.dump({'uni': uni, 'bi': bi, 'FLOOR': FLOOR}, open(_ptp_config.value('input_a508869044'), 'wb'), -1)
print('EM LM ready')
