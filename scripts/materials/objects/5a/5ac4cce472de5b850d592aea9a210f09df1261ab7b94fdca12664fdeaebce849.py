raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
import numpy as np
msgs = json.load(open(_ptp_config.value('input_66bae0808b')))
uni = pickle.load(open(_ptp_config.value('input_d1654662e2'), 'rb'))['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(_ptp_config.value('input_ca22ad8ad9'))
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)

def dec(m):
    out = []
    for c in m:
        if c == '0a':
            out.append('⏎')
            continue
        mi = bestM[sym2id[c]]
        out.append(chars[mi] if mi < len(chars) else '')
    return ''.join(out)
for m in msgs[:20]:
    print(dec(m))
