raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections, math
import numpy as np
blocks = pickle.load(open(_ptp_config.value('input_1f8bee0ecb'), 'rb'))
D = pickle.load(open(_ptp_config.value('input_cba14c5f38'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = dict(D['uni'])
vocab = sorted({a for a, b in bi} | {b for a, b in bi} | set(uni))
vidx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)
cands = [chr(o) for o in range(12353, 12439)]
cands += list('、。，．・「」『』（）ー…‥！？〜～％＆\u30000123456789')
cands = [c for c in cands if c in vidx]
K = len(cands)
ci = {c: i for i, c in enumerate(cands)}
NCODE = 256
Ncc = np.zeros((NCODE, NCODE))
R = np.zeros((NCODE, V))
S = np.zeros((NCODE, V))

def toks_of(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    ch = b[m:m + 2].decode('cp932')
                    if ch in vidx:
                        out.append(('s', ch))
                except Exception:
                    pass
                m += 2
                continue
        out.append(('c', x))
        m += 1
    return out
for b in blocks:
    ts = toks_of(b)
    prev = None
    for k, t in ts:
        cur = ('c', t) if k == 'c' else ('s', t)
        if prev is not None:
            a, b2 = (prev, cur)
            if a[0] == 'c' and b2[0] == 'c':
                Ncc[a[1], b2[1]] += 1
            elif a[0] == 'c' and b2[0] == 's':
                R[a[1], vidx[b2[1]]] += 1
            elif a[0] == 's' and b2[0] == 'c':
                S[b2[1], vidx[a[1]]] += 1
        prev = cur
cnt = Ncc.sum(1) + R.sum(1) + S.sum(1)
top = [c for c in range(NCODE) if cnt[c] >= 1200]
print('solving', len(top), 'codes, coverage %.1f%%' % (100 * sum((cnt[c] for c in top)) / cnt.sum()))
pickle.dump({'Ncc': Ncc, 'R': R, 'S': S, 'vocab': vocab, 'cands': cands, 'top': top, 'cnt': cnt}, open(_ptp_config.value('input_6a05872cbb'), 'wb'), -1)
print('saved', 'V', V, 'K', K)
