"""Iterate: keep only blocks that decode with the current map (few unknown codes),
   rebuild counts, re-solve."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, collections, math
import numpy as np
mp = pickle.load(open(_ptp_config.value('input_1353ea8f99'), 'rb'))['mapping']
blocks = pickle.load(open(_ptp_config.value('input_8981ab7f71'), 'rb'))

def analyze(b):
    m = 0
    known = 0
    unk = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            m += 2
            known += 1
            continue
        if x in mp:
            known += 1
        else:
            unk += 1
        m += 1
    return (known, unk)
good = []
bad = 0
for b in blocks:
    k, u = analyze(b)
    if k + u == 0:
        continue
    if u / (k + u) <= 0.25 and k >= 2:
        good.append(b)
    else:
        bad += 1
print('blocks', len(blocks), 'good', len(good), 'bad', bad)
print('good bytes', sum((len(b) for b in good)))
pickle.dump(good, open(_ptp_config.value('input_6c6959b0ad'), 'wb'), -1)

def dec(b):
    out = []
    m = 0
    while m < len(b):
        x = b[m]
        if 129 <= x <= 159 or 224 <= x <= 239:
            if m + 1 < len(b):
                try:
                    out.append(b[m:m + 2].decode('cp932'))
                except:
                    out.append('?')
                m += 2
                continue
        out.append(mp.get(x, '[%02x]' % x))
        m += 1
    return ''.join(out)
for b in good[:5] + good[500:510] + good[5000:5010]:
    print(repr(dec(b)))
