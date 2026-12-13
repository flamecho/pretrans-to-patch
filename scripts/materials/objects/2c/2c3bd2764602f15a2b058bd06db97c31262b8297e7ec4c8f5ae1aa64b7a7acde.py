raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
import numpy as np
msgs = json.load(open(_ptp_config.value('input_dbd17291fd')))
lm = pickle.load(open(_ptp_config.value('input_00f2e28b63'), 'rb'))
uni = lm['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(_ptp_config.value('input_ee9e5186ef'))
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)
V = len(chars)

def dec(m):
    out = []
    for c in m:
        if c == '0a':
            out.append('⏎')
            continue
        i = sym2id.get(c)
        mi = bestM[i]
        out.append(chars[mi] if mi < V else '␊')
    return ''.join(out)
for m in msgs[:30]:
    print(dec(m))
