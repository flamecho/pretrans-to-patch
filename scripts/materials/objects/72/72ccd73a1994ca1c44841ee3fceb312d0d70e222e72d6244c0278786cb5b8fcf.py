raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle
import numpy as np
msgs = json.load(open(_ptp_config.value('input_364f681903')))
uni = pickle.load(open(_ptp_config.value('input_eec6abc380'), 'rb'))['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(_ptp_config.value('input_404f7b9098'))
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)

def dec(m):
    out = []
    for c in m:
        if c == '0a':
            continue
        mi = bestM[sym2id[c]]
        out.append(chars[mi] if mi < len(chars) else '')
    return ''.join(out).strip()
lines = []
for m in msgs:
    t = dec(m)
    if t:
        lines.append(t)
with open(_ptp_config.value('input_708e4d94d3'), 'w', encoding='utf-8-sig') as f:
    for t in lines:
        f.write(t + '\n')
print('lines:', len(lines))
for t in lines[:12]:
    print(' ', t[:60])
