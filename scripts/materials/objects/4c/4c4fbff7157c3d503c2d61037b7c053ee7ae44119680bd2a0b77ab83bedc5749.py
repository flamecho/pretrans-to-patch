raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, pickle
import numpy as np
msgs = json.load(open(_ptp_config.value('input_1544f875b3')))
uni = pickle.load(open(_ptp_config.value('input_de311f1892'), 'rb'))['uni']
chars = sorted([c for c in uni if c != '\n'])
bestM4 = np.load(_ptp_config.value('input_1fa2868f42'))
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
found = collections.Counter()
for m in msgs:
    n = len(m)
    i = 0
    while i < n:
        c = m[i]
        j = i
        while j < n and m[j] == c:
            j += 1
        if j - i == 6:
            found[c] += 1
        i = j
for c, n in found.most_common(10):
    mi = bestM4[sym2id[c]]
    print(f'code {c} run6 x{n} -> char4 {chars[mi]!r}')
