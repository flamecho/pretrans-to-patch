raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, collections, pickle, numpy as np
msgs = json.load(open(_ptp_config.value('input_36701925ad')))
lm = pickle.load(open(_ptp_config.value('input_d2cac9ddc0'), 'rb'))
uni = lm['uni']
chars = sorted([c for c in uni if c != '\n'])
bestM4 = np.load(_ptp_config.value('input_c07338e7ae'))
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
runs = collections.Counter()
for m in msgs:
    n = len(m)
    i = 0
    while i < n:
        c = m[i]
        j = i
        while j < n and m[j] == c:
            j += 1
        if j - i >= 2 and c != '0a':
            runs[c, j - i] += 1
        i = j
for (c, L), n in runs.most_common(20):
    mi = bestM4[sym2id[c]]
    print(f"code {c} run{L}: x{n} -> char4 {(chars[mi] if mi < len(chars) else '?')!r}")
