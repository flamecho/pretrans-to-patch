raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, numpy as np
W = _ptp_config.value('input_c862a4e7be')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
uni = pickle.load(open(W + 'lm.pkl', 'rb'))['uni']
chars = sorted([c for c in uni if c != '\n']) + ['＄']
bestM = np.load(W + 'bestM7.npy')
sym2id = {}
for m in msgs:
    for c in m:
        if c != '0a' and c not in sym2id:
            sym2id[c] = len(sym2id)

def dec1(code):
    if code not in sym2id:
        return '?'
    mi = bestM[sym2id[code]]
    return chars[mi] if mi < len(chars) else '?'
from collections import Counter
cnt = Counter()
for m in msgs:
    for c in m:
        if c != '0a':
            cnt[c] += 1

def idx(c):
    v = int(c, 16)
    return ((v >> 8) - 129) * 256 + (v & 255)
items = sorted(cnt.items(), key=lambda kv: idx(kv[0]))
out = []
for c, n in items:
    out.append('%d:%s=%s(%d)' % (idx(c), c, dec1(c), n))
for i in range(0, len(out), 12):
    print(' | '.join(out[i:i + 12]))
