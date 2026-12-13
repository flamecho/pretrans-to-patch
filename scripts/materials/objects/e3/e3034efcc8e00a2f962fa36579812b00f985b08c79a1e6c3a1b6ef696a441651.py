raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
import numpy as np
msgs = json.load(open(_ptp_config.value('input_e8669f97b4')))
uni = pickle.load(open(_ptp_config.value('input_ef2fe99296'), 'rb'))['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(_ptp_config.value('input_58dc2824a8'))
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
        out.append(chars[mi] if mi < len(chars) else '␊')
    return ''.join(out)
n = 0
for m in msgs:
    s = ' '.join(m)
    if '8e13 8e13 8e13 8e13 8e13 8e13' in s:
        print('HEX:', s[:120])
        print('DEC:', dec(m))
        print()
        n += 1
    if n >= 2:
        break
