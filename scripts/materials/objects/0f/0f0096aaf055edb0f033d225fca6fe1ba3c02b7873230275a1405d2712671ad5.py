raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
import numpy as np
msgs = json.load(open(_ptp_config.value('input_7cd0618d5b')))
lm = pickle.load(open(_ptp_config.value('input_fad07d8d0b'), 'rb'))
uni = lm['uni']
chars = sorted([c for c in uni if c != '\n'])
bestM = np.load(_ptp_config.value('input_63b48398ff'))
sym_index = json.load(open(_ptp_config.value('input_0d56a43c86')))
sym2id = {}
tokens = []
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
id2sym = {v: k for k, v in sym2id.items()}
V = len(chars)

def dec(m):
    out = []
    for c in m:
        if c == '0a':
            out.append('⏎')
            continue
        i = sym2id.get(c)
        if i is None:
            out.append('')
            continue
        mi = bestM[i]
        out.append(chars[mi] if mi < V else '␊')
    return ''.join(out)
for m in msgs[:25]:
    print(dec(m))
