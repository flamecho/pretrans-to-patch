raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json, pickle, math
from collections import Counter
W = _ptp_config.value('input_a7b0c4e171')
msgs = json.load(open(W + 'full_msgs.json', encoding='utf-8'))
L = pickle.load(open(W + 'lm.pkl', 'rb'))
big = dict(L['logbi_keys'])
FLOOR = L['FLOOR']
uni = L['uni']
seq = []
for lead in range(129, 256):
    if 160 <= lead <= 223:
        continue
    if lead in (253, 254, 255):
        continue
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            ch = bytes([lead, trail]).decode('cp932')
            if len(ch) == 1:
                seq.append(ch)
        except Exception:
            pass

def idx(code):
    v = int(code, 16)
    return ((v >> 8) - 129) * 256 + (v & 255)
sample = msgs[:3000]
codes = Counter()
for m in sample:
    for c in m:
        if c != '0a':
            codes[c] += 1
res = []
for K in range(-260, 460):
    mp = {}
    for c in codes:
        j = idx(c) + K
        if 0 <= j < len(seq):
            mp[c] = seq[j]
    lg = 0.0
    for m in sample[:1500]:
        prev = '\x00'
        for c in m:
            if c == '0a':
                prev = '\x00'
                continue
            ch = mp.get(c)
            if ch is None:
                continue
            lg += big.get((prev, ch), FLOOR)
            prev = ch
    res.append((lg, K))
res.sort(reverse=True)
print('top K by LM (dense-seq model):')
for lg, K in res[:15]:
    print('K=%d  lg=%.0f' % (K, lg))
print('worst:', [(K, round(lg)) for lg, K in res[-3:]])
