"""Solve the single-byte substitution cipher of Haruka1 Ultimate script.
Uses the Japanese bigram LM (tmp7/lm.pkl) + coordinate ascent / SA.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, pickle, collections, math, random
import numpy as np
random.seed(1)
np.random.seed(1)
D = pickle.load(open(_ptp_config.value('input_26bcce7b8c'), 'rb'))
FLOOR = D['FLOOR']
bi = dict(D['logbi_keys'])
uni = dict(D['uni'])
print('bigram types', len(bi), 'unigram types', len(uni), 'FLOOR', FLOOR)
T = pickle.load(open(_ptp_config.value('input_00ae46e170'), 'rb'))
toks = T['toks']
print('tokens', len(toks))
vocab = sorted({a for a, b in bi} | {b for a, b in bi} | set(uni))
vidx = {c: i for i, c in enumerate(vocab)}
V = len(vocab)
print('vocab', V)
cands = [chr(o) for o in range(12353, 12439)]
cands += list('、。，．・「」『』（）ー…‥！？〜～％＆\u30000123456789')
cands = [c for c in cands if c in vidx]
cidx = {c: i for i, c in enumerate(cands)}
K = len(cands)
print('candidates', K)
codes = collections.Counter((t for k, t in toks if k == 'c'))
NCODE = 256
Ncc = np.zeros((NCODE, NCODE))
Rck = np.zeros((NCODE, V))
Skc = np.zeros((NCODE, V))
prev = None
for k, t in toks:
    cur = ('c', t) if k == 'c' else ('s', t) if t in vidx else None
    if cur is None:
        prev = None
        continue
    if prev is not None:
        a, b = (prev, cur)
        if a[0] == 'c' and b[0] == 'c':
            Ncc[a[1], b[1]] += 1
        elif a[0] == 'c' and b[0] == 's':
            Rck[a[1], vidx[b[1]]] += 1
        elif a[0] == 's' and b[0] == 'c':
            Skc[b[1], vidx[a[1]]] += 1
    prev = cur
cnt = np.array([codes.get(c, 0) for c in range(NCODE)], dtype=float)
top = [c for c in range(NCODE) if cnt[c] >= 1500]
print('codes to solve (>=1500 occ):', len(top), 'covering %.1f%%' % (100 * sum((cnt[c] for c in top)) / cnt.sum()))
pickle.dump({'Ncc': Ncc, 'Rck': Rck, 'Skc': Skc, 'vocab': vocab, 'cands': cands, 'top': top, 'cnt': cnt}, open(_ptp_config.value('input_1108cf49ea'), 'wb'), -1)
print('saved counts')
